# SPDX-License-Identifier: Apache-2.0

"""Prepare the unsigned DTS:X Ultra APK from ShadoV 0.9.17.

Run from the Android root with PYTHONPATH=tools/extract-utils. Sign the
result with the ROM release key, verify the signature and 16 KiB alignment,
then replace the vendor APK and update its pin in proprietary-files.txt.
"""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_STORED, ZipFile, ZipInfo

from extract_utils.tools import android_root, apktool_path, build_tools_dir, java_path
from extract_utils.utils import file_path_sha1, run_cmd


def build(file_path, work):
    src = Path(__file__).parent
    app = work / 'app'
    apktool = [java_path, '-jar', apktool_path]
    framework = ['-p', str(work / 'framework')]
    run_cmd(apktool + ['d', '-o', str(app), file_path] + framework)
    run_cmd(['git', 'apply', str((src / 'service.patch').resolve())], cwd=app)
    run_cmd(apktool + ['b', '--no-apk', str(app)] + framework)

    prebuilts = Path(android_root, 'prebuilts')
    sdk = str(prebuilts / 'sdk/36/system/android.jar')
    classes = work / 'classes'
    classes.mkdir()
    run_cmd([str(Path(java_path).with_name('javac')), '--release', '11', '-Xlint:all',
             '-Werror', '-cp', sdk, '-d', str(classes), str(src / 'MusicSessions.java')])
    run_cmd([java_path, '-cp', str(prebuilts / 'r8/r8.jar'), 'com.android.tools.r8.D8',
             '--min-api', '35', '--lib', sdk, '--output', str(work),
             *sorted(str(path) for path in classes.rglob('*.class'))])

    # Preserve the original resources, native libraries and primary dex.
    built = app / 'build/apk'
    output = work / 'unsigned.apk'
    with ZipFile(file_path) as original, ZipFile(output, 'w') as result:
        for entry in original.infolist():
            name = entry.filename
            data = (built / name).read_bytes() if name in (
                'AndroidManifest.xml', 'classes2.dex') else original.read(entry)
            result.writestr(entry, data)
        result.writestr(ZipInfo('classes3.dex'), (work / 'classes.dex').read_bytes(),
                        compress_type=ZIP_STORED)

    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original')
    parser.add_argument('unsigned')
    args = parser.parse_args()
    if file_path_sha1(args.original) != "788817b2cdd44782c4f3db69bb594bcdf3ceef0e":
        parser.error('Expected the original ShadoV DTS:X Ultra 0.9.17 APK')
    if Path(args.unsigned).exists():
        parser.error('Output already exists')

    with TemporaryDirectory() as tmp:
        apk = build(args.original, Path(tmp))
        run_cmd([str(Path(build_tools_dir, 'zipalign')), '-P', '16', '4', str(apk), args.unsigned])


if __name__ == '__main__':
    main()
