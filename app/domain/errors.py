# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

class Pending(Exception):
    """远程任务尚未完成，回队查询已有任务，避免重新付费提交。

    Remote task still pending; requeue status checks for the existing task instead of submitting
    another paid request.
    """


class TextSubmissionUnconfirmed(ValueError):
    """文本请求已提交但没有保存结果；保留原请求，不重复提交。

    Text request submitted without a saved result; retain the original request without resubmission.
    """


class FileError(Exception):
    """文件访问或上传失败，由传输边界转换成对应状态。

    File access or upload failure; the transport boundary maps it to the appropriate status.
    """

    def __init__(self, status_code, detail):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail
