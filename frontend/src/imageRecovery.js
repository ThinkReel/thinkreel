/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

import { t } from "./i18n.js";

import { imageProgress } from "./imageProgress.js";

export function imageRecovery(asset, jobs = [], next) {
  const records = [asset.reference || {}, ...(asset.variants || [])];
  const unknown = records.some((record, index) => record.status === "submitting"
    && !imageProgress(record, jobs, index === 0 ? "references" : "variants", next, asset.id));
  const rejected = records.some((record, index) => record.error?.kind === "content_rejected"
    && !imageProgress(record, jobs, index === 0 ? "references" : "variants", next, asset.id));
  return { unknown, rejected, message: unknown
    ? t("图片原请求结果待核实。核实后可修改重试，或导入已有参考图片。")
    : rejected ? t("参考图片未通过内容检查。请调整画面描述，或导入参考图片后继续。")
    : asset.reference?.status === "ready" ? t("当前参考图片已准备好。提交修改后会自动生成新版，完成后请重新确认。")
    : t("等待参考素材") };
}
