# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""云对象存储适配器；持久化对象键，不将供应商临时 URL 当作文件身份。

Cloud object storage adapters persist object keys, not temporary provider URLs as file
identities.
"""
import os


class ObjectStore:
    def __init__(self, config, client=None):
        self.config = config
        if client is not None:
            self.client = client
            return
        key = os.getenv(config.access_key_env, "")
        secret = os.getenv(config.secret_key_env, "")
        token = os.getenv(config.session_token_env) or None
        try:
            if config.provider == "oss":
                import oss2
                auth = oss2.StsAuth(key, secret, token) if token else oss2.Auth(key, secret)
                client = oss2.Bucket(auth, config.endpoint, config.bucket, connect_timeout=30)
            elif config.provider == "cos":
                from qcloud_cos import CosConfig, CosS3Client
                options = dict(Region=config.region, SecretId=key, SecretKey=secret, Token=token, Scheme="https")
                if config.endpoint:
                    options["Endpoint"] = config.endpoint.removeprefix("https://")
                client = CosS3Client(CosConfig(**options))
            elif config.provider == "tos":
                import tos
                client = tos.TosClientV2(key, secret, config.endpoint, config.region, security_token=token)
        except ImportError as exc:
            raise ValueError("对象存储需要安装 thinkreel[object-storage]") from exc
        self.client = client

    def put(self, key, path):
        if self.config.provider == "oss":
            self.client.put_object_from_file(key, str(path))
        elif self.config.provider == "cos":
            self.client.upload_file(Bucket=self.config.bucket, Key=key, LocalFilePath=str(path))
        elif self.config.provider == "tos":
            self.client.put_object_from_file(self.config.bucket, key, file_path=str(path))

    def get(self, key, path):
        if self.config.provider == "oss":
            self.client.get_object_to_file(key, str(path))
        elif self.config.provider == "cos":
            self.client.download_file(Bucket=self.config.bucket, Key=key, DestFilePath=str(path))
        elif self.config.provider == "tos":
            self.client.get_object_to_file(self.config.bucket, key, file_path=str(path))

    def url(self, key):
        if self.config.provider == "oss":
            return self.client.sign_url("GET", key, 3600)
        if self.config.provider == "cos":
            return self.client.get_presigned_download_url(Bucket=self.config.bucket, Key=key, Expired=3600)
        if self.config.provider == "tos":
            from tos.enum import HttpMethodType
            return self.client.pre_signed_url(
                HttpMethodType.Http_Method_Get, self.config.bucket, key, expires=3600
            ).signed_url
