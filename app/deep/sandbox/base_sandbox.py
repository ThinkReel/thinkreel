# Copyright (c) 2025 Beijing Volcano Engine Technology Co., Ltd. and/or its affiliates.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""sandbox backend request/response models"""
from dataclasses import dataclass
from typing import Optional

from deepagents.backends.protocol import FileUploadResponse as DeepAgentsFileUploadResponse
from pydantic import BaseModel


class TosMountPoint(BaseModel):
    mount_tos_bucket: str
    mount_tos_path: str
    mount_local_path: str

@dataclass
class FileUploadResponse(DeepAgentsFileUploadResponse):
    """file upload response"""
    path: str
    error: Optional[str] = None
    size: int = 0
