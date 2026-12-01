import React, { useEffect, useRef, useState } from "react";
import { t } from "../i18n";
import { MediaPreview } from "./MediaPreview";

export default function VoiceDialog({ project, episode, shot: initialShot, api, disabled, onSave, onClose }) {
  const dialog = useRef(null);
  const savingRef = useRef(false);
  const shots = episode.shots.filter(s => s.narration?.trim());
  const [shotId, setShotId] = useState(initialShot?.id || shots[0]?.id);
  const shot = shots.find(s => s.id === shotId);
  const [catalog, setCatalog] = useState(null);
  const [value, setValue] = useState({});
  const [search, setSearch] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [loading, setLoading] = useState(true);
  const model = catalog?.models.find(m => m.model_code === value.model_code);
  const locked = saving || loading || disabled;
  useEffect(() => {
    dialog.current.showModal();
    return () => dialog.current?.close();
  }, []);
  useEffect(() => {
    let cancelled = false;
    setLoading(true); setError(""); setCatalog(null); setSearch("");
    api.json(`/api/projects/${project.id}/episodes/${episode.script.number}/shots/${shotId}/voice/options`)
      .then(data => {
        if (cancelled) return;
        setCatalog(data);
        setValue({ model_code: data.model_code, voice_id: data.voice_id,
          ...data.settings, instructions: data.instructions || "" });
      }).catch(failure => { if (!cancelled) setError(failure.message); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [api, project.id, episode.script.number, shotId]);
  async function save(event) {
    event.preventDefault();
    if (locked || savingRef.current || !model || !value.voice_id) return;
    savingRef.current = true; setSaving(true); setError("");
    try {
      const body = { ModelCode: value.model_code, VoiceId: value.voice_id };
      for (const key of ["speed", "vol", "pitch", "instructions"])
        if (model.controls[key]) body[key[0].toUpperCase() + key.slice(1)] = value[key];
      await onSave(project.id, episode.script.number, shotId, body);
      onClose();
    } catch (failure) { setError(failure.message); }
    finally { savingRef.current = false; setSaving(false); }
  }
  const voices = (model?.voice_ids || []).filter(id => `${id} ${model.voice_names[id] || ""}`
    .toLowerCase().includes(search.toLowerCase()));
  return <dialog ref={dialog} className="revision-dialog narration-dialog voice-dialog"
    aria-labelledby="voice-title" onCancel={event => { if (saving) event.preventDefault(); else onClose(); }}>
    <form onSubmit={save}>
      <div className="revision-header">
        <div><span className="revision-eyebrow">{t("第 {0} 集 · 镜头 {1}", [episode.script.number, shot?.order])}</span>
          <h2 id="voice-title">{t("调整镜头声音")}</h2><p>{t("为这句台词选择合适的声线。")}</p></div>
        <button type="button" className="revision-close" disabled={saving} aria-label={t("关闭")} onClick={onClose}>×</button>
      </div>
      <div className="revision-body">
        <aside className="revision-context">
          <label>{t("选择镜头")}<select value={shotId} disabled={saving} onChange={e => setShotId(e.target.value)}>
            {shots.map(s => <option key={s.id} value={s.id}>{t("镜头")} {s.order}</option>)}
          </select></label>
          <p className="voice-line">{shot?.narration}</p>
          {shot?.voice?.file && <><span className="revision-section-label">{t("当前配音")}</span>
            <MediaPreview artifact={shot.voice} kind="audio" api={api} onError={setError} /></>}
          {shot?.voice?.voice_name && <p>{shot.voice.voice_name} · {shot.voice.actual_model}</p>}
          {!!shot?.voice_history?.length && <details><summary>{t("之前的配音")}</summary>
            {shot.voice_history.filter(v => v.file).map((v, i) =>
              <MediaPreview key={`${v.file}:${i}`} artifact={v} kind="audio" api={api} onError={setError} />)}
          </details>}
        </aside>
        <div className="revision-editor voice-controls">
          {loading ? <p role="status">{t("正在加载可用音色…")}</p> : catalog && <>
            <label>{t("配音模型")}<select value={value.model_code} disabled={locked} onChange={e => {
              const next = catalog.models.find(m => m.model_code === e.target.value);
              setValue({ model_code: next.model_code, voice_id: next.default_voice_id,
                speed: 1, vol: 1, pitch: 0, instructions: "" });
            }}>{catalog.models.map(m => <option key={m.model_code} value={m.model_code}>{m.model_code} · {m.model}</option>)}</select></label>
            <label>{t("搜索音色")}<input value={search} disabled={locked} placeholder={t("如：男童、女童、温柔")}
              onChange={e => setSearch(e.target.value)} /></label>
            <label>{t("音色")}<select value={value.voice_id} disabled={locked} onChange={e => setValue(v => ({ ...v, voice_id: e.target.value }))}>
              {!voices.includes(value.voice_id) && <option value={value.voice_id}>{model?.voice_names[value.voice_id] || value.voice_id}</option>}
              {voices.map(id => <option value={id} key={id}>{model.voice_names[id] || id} · {id}</option>)}
            </select></label>
            {!voices.length && <p className="muted">{t("没有匹配的音色，请调整搜索词。")}</p>}
            <div className="voice-sliders">{[
              ["speed", "语速", 0.5, 2, 0.05], ["pitch", "音调", -12, 12, 1], ["vol", "音量", 0.1, 10, 0.1],
            ].filter(([key]) => model?.controls[key]).map(([key, label, min, max, step]) =>
              <label key={key}>{t(label)} <output>{value[key]}</output><input type="range" aria-label={t(label)} min={min} max={max}
                step={step} value={value[key]} disabled={locked} onChange={e => setValue(v => ({ ...v, [key]: Number(e.target.value) }))} /></label>)}</div>
            {model?.controls.instructions && <label>{t("声音风格指令")}<textarea value={value.instructions} disabled={locked}
              maxLength={1000} onChange={e => setValue(v => ({ ...v, instructions: e.target.value }))} /></label>}
            <p className="revision-next">{t("保存后只更新本镜头声音。继续制作或重新合成时生成新配音，按所选模型计费；当前音频是修改前的试听。")}</p>
            {model && <p className="muted">{t("本句配音预估")} ≈ ¥{(Array.from(shot?.narration || "").length / 1000 * model.unit_price).toFixed(4)}</p>}
          </>}
          {error && <p className="revision-error" role="alert">{t(error)}</p>}
        </div>
      </div>
      <div className="revision-footer"><span>{t("手动选择优先于自动童声匹配")}</span>
        <div><button type="button" disabled={saving} onClick={onClose}>{t("取消")}</button>
          <button className="revision-save" disabled={locked || !model || !value.voice_id}>
            {t(saving ? "正在保存…" : "保存本镜声音")}</button></div></div>
    </form>
  </dialog>;
}
