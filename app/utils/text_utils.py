# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

def extract_part_line(text: str, line_num: int = 2000, top: bool = True):
    lines = text.split('\n')
    if top:
        # 保留前line_num行
        # Keep the first line_num lines.
        if len(lines) > line_num:
            text = '\n'.join(lines[:line_num])
    else:
        # 保留后line_num行
        # Keep the last line_num lines.
        if len(lines) > line_num:
            text = '\n'.join(lines[-line_num:])
    return text
