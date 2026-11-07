#
# SPDX-FileCopyrightText: The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#

from pathlib import Path

from extract_utils import fixups_blob

# The appended firmware starts immediately after the
# ELF section headers at file offset 0x357a90.
ELF_END = 0x357A90

OPEN_PATCHES = (
    fixups_blob.blob_fixup()
    # Open the external firmware to find the selected chip's image.
    # Before: [
    #  bl getpid@plt
    #  mov w4, w0
    #  adrp x3, 0x53000
    #  add x3, x3, #0xd15  // "/proc/%d/exe"
    #  add x0, sp, #0x200
    #  mov w1, #0x40
    #  mov w2, #0x40
    #  bl 0xb8248  // format the proc path
    #  add x0, sp, #0x200
    #  mov x1, sp
    #  mov w2, #0x200
    #  bl readlink@plt
    #  cmn x0, #0x1
    #  b.eq 0xb8e48
    # ]
    # After: [
    #  mov x0, sp
    #  adr x1, 0xb8d3c  // "/vendor/firmware/gnss.bin"
    #  mov w2, #0x1a
    #  bl memcpy@plt
    #  b 0xb8d60  // original fopen setup, past the path literal
    # ]
    .sig_replace(
        '26 5f 0a 94 e4 03 00 2a c3 fc ff f0 63 54 34 91 '
        'e0 03 08 91 01 08 80 52 02 08 80 52 41 fd ff 97 '
        'e0 03 08 91 e1 03 00 91 02 40 80 52 43 5f 0a 94 '
        '1f 04 00 b1 60 07 00 54',
        'e0 03 00 91 81 00 00 10 42 03 80 52 e3 5e 0a 94 0a 00 00 14 '
        + b'/vendor/firmware/gnss.bin\0'.hex(' ')
        + ' 00' * 10,
    )
    # Reopen the same firmware when reading the chip configuration.
    # Before: [
    #  bl getpid@plt
    #  mov w4, w0
    #  adrp x3, 0x53000
    #  add x3, x3, #0xd15  // "/proc/%d/exe"
    #  add x0, sp, #0x200
    #  mov w1, #0x40
    #  mov w2, #0x40
    #  bl 0xb8248  // format the proc path
    #  add x0, sp, #0x200
    #  mov x1, sp
    #  mov w2, #0x200
    #  bl readlink@plt
    # ]
    # After: [
    #  mov x0, sp
    #  adr x1, 0xb8d3c  // "/vendor/firmware/gnss.bin"
    #  mov w2, #0x1a
    #  bl memcpy@plt
    #  b 0xb8f70  // original fopen setup
    # ]
    .sig_replace(
        'a0 5e 0a 94 e4 03 00 2a c3 fc ff f0 63 54 34 91 '
        'e0 03 08 91 01 08 80 52 02 08 80 52 bb fc ff 97 '
        'e0 03 08 91 e1 03 00 91 02 40 80 52 bd 5e 0a 94',
        'e0 03 00 91 c1 ef ff 10 42 03 80 52 5d 5e 0a 94 08 00 00 14'
        + ' 00' * 28,
    )
)


def validate_firmware(data, start):
    end = len(data)
    if end <= start:
        raise ValueError('gpsd firmware is missing')

    while end > start:
        trailer_offset = end - 42
        # Chip family, decimal image size, configuration offset, RFIC ID.
        fields = data[trailer_offset:end].split(b'-')
        if (
            [len(field) for field in fields] != [4, 11, 16, 8]
            or not fields[0].startswith(b'K')
            or not fields[0][1:].isdigit()
            or not fields[1].isdigit()
        ):
            raise ValueError(
                f'invalid gpsd firmware trailer at {trailer_offset:#x}'
            )

        size = int(fields[1])
        end = trailer_offset - size
        if size == 0 or end < start:
            raise ValueError(
                f'invalid gpsd firmware size at {trailer_offset:#x}'
            )


def blob_fixup(ctx, file, file_path, **_kwargs):
    path = Path(file_path)
    data = path.read_bytes()

    validate_firmware(data, ELF_END)
    firmware = path.parents[2] / 'firmware/gnss.bin'
    firmware.parent.mkdir(parents=True, exist_ok=True)
    firmware.write_bytes(data[ELF_END:])
    path.write_bytes(data[:ELF_END])
    OPEN_PATCHES.run(ctx, file, file_path)
