#!/usr/bin/env -S PYTHONPATH=../../../tools/extract-utils python3
#
# SPDX-FileCopyrightText: The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#

from functools import partial

from extract_utils.file import File
from extract_utils.fixups_blob import (
    blob_fixup,
    blob_fixups_user_type,
)
from extract_utils.fixups_lib import (
    lib_fixups,
    lib_fixups_user_type,
)
from extract_utils.main import (
    ExtractUtils,
    ExtractUtilsModule,
)
from extract_utils.makefiles import write_product_copy_files


namespace_imports = [
    'device/samsung/s5e8825-common',
    'hardware/samsung',
    'hardware/samsung_slsi-linaro/exynos',
    'hardware/samsung_slsi-linaro/graphics',
]

blob_fixups: blob_fixups_user_type = {
    # GNSS
    'vendor/bin/hw/gpsd': blob_fixup()
        .patch_file('scripts/blob-patches/gpsd.py', need_tmp_dir=False)
        .replace_needed('libcrypto.so', 'libcrypto-v33.so'),
    'vendor/bin/hw/vendor.samsung.hardware.gnss-service': blob_fixup()
        # Only require successful registration of the standard IGnss service
        # Before: [cbnz w8,0x0017fdac]
        # After: [nop]
        .sig_replace('a8 43 5f b8 48 01 00 35', 'a8 43 5f b8 1f 20 03 d5')
        # Skip ISehGnss registration
        # Before: [
        #  sub x8,x29,#0x80
        #  str x8,[sp, #0x38]
        # ]
        # After: [
        #  stp xzr,xzr,[x29, #-0x80]
        #  b 0x0017fd74
        # ]
        .sig_replace('a8 03 02 d1 e8 1f 00 f9', 'bf 7f 38 a9 48 00 00 14'),
    'vendor/etc/init/init.gps.rc': blob_fixup().regex_replace('.sh', 'd /vendor/etc/gnss/gps.cfg'),
    (
        'vendor/etc/init/init.gps.rc',
        'vendor/etc/init/vendor.samsung.hardware.gnss-service.rc',
    ): blob_fixup().regex_replace(r'\n.*:[\s\S]*', ''),
    # Neural Networks
    'vendor/lib64/libeden_ud_gpu.so': blob_fixup()
        .add_needed('libeden_ud_cpu.so')
        .replace_needed('libOpenCL.so', 'libGLES_mali.so'),
    'vendor/lib64/libeden_wrapper_sdk.so': blob_fixup().add_needed('libc++_ndk.samsung.so'),
    # RIL
    'vendor/etc/init/init.vendor.rilcommon.rc': blob_fixup().regex_replace('\n.*\n.*n}\n', ''),
    # Sensors
    (
        'vendor/lib64/sensors.inputvirtual.so',
        'vendor/lib64/sensors.sensorhub.so',
    ): blob_fixup().remove_needed('libhidltransport.so'),
}  # fmt: skip

lib_fixups: lib_fixups_user_type = {
    **lib_fixups,
    # Security - TEEGRIS
    'libuuid': lambda lib, *_: f'{lib}.vendor'
}  # fmt: skip

module = ExtractUtilsModule(
    's5e8825-common',
    'samsung',
    namespace_imports=namespace_imports,
    blob_fixups=blob_fixups,
    lib_fixups=lib_fixups,
)

module.proprietary_files[0].add_post_makefile_generation_fn(
    partial(write_product_copy_files, files=[File('vendor/firmware/gnss.bin')]),
)

module.add_proprietary_file(
    'products/ril/proprietary-files.txt'
).add_copy_files_guard('TARGET_HAS_RIL', 'true')

if __name__ == '__main__':
    utils = ExtractUtils.device(module)
    utils.run()
