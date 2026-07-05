# SPDX-License-Identifier: Apache-2.0

from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

from extract_utils.tools import android_root, apktool_path, build_tools_dir, java_path
from extract_utils.utils import file_path_sha1, run_cmd


def blob_fixup(ctx, file, file_path, *, tmp_dir):
    if file_path_sha1(file_path) != file.hash:
        raise ValueError('Unexpected DTSXULTRA APK')

    src = Path(__file__).parent
    work = Path(tmp_dir)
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

    run_cmd([str(Path(build_tools_dir, 'zipalign')), '-f', '-P', '16', '4', str(output), file_path])
