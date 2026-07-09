const DIMENSIONS = [
  { key: "clarity", label: "视觉清晰度 (clarity)" },
  { key: "faithfulness", label: "内容准确性 (faithfulness)" },
  { key: "alignment", label: "跨模态对齐度 (alignment)" },
  { key: "argument_support", label: "论点支撑力 (argument_support)" },
];

const state = {
  figures: [],
  currentIndex: 0,
  annotations: new Map(),
};

const els = {
  annotatorInput: document.getElementById("annotatorInput"),
  figuresFile: document.getElementById("figuresFile"),
  importFile: document.getElementById("importFile"),
  prevBtn: document.getElementById("prevBtn"),
  nextBtn: document.getElementById("nextBtn"),
  saveBtn: document.getElementById("saveBtn"),
  exportBtn: document.getElementById("exportBtn"),
  addEvidenceBtn: document.getElementById("addEvidenceBtn"),
  statusText: document.getElementById("statusText"),
  sampleMeta: document.getElementById("sampleMeta"),
  figureImage: document.getElementById("figureImage"),
  captionText: document.getElementById("captionText"),
  paragraphsText: document.getElementById("paragraphsText"),
  nearbyText: document.getElementById("nearbyText"),
  scoreSection: document.getElementById("scoreSection"),
  evidenceList: document.getElementById("evidenceList"),
  dimensionTemplate: document.getElementById("dimensionTemplate"),
  evidenceTemplate: document.getElementById("evidenceTemplate"),
};

init();

function init() {
  renderDimensionCards();
  ensureAtLeastOneEvidence();
  bindEvents();
  restoreLocalState();
  refreshStatus("未加载数据");
}

function bindEvents() {
  els.figuresFile.addEventListener("change", onLoadFiguresFile);
  els.importFile.addEventListener("change", onImportAnnotations);
  els.prevBtn.addEventListener("click", () => navigate(-1));
  els.nextBtn.addEventListener("click", () => navigate(1));
  els.saveBtn.addEventListener("click", () => {
    const result = saveCurrentAnnotation();
    refreshStatus(result.ok ? `已保存：${result.message}` : `保存失败：${result.message}`);
  });
  els.exportBtn.addEventListener("click", onExportAnnotations);
  els.addEvidenceBtn.addEventListener("click", () => addEvidenceItem("", "caption"));
  els.annotatorInput.addEventListener("input", persistLocalState);
  els.scoreSection.addEventListener("input", persistLocalState);
  els.scoreSection.addEventListener("change", persistLocalState);
  document.addEventListener("keydown", (e) => {
    if (e.key === "ArrowLeft") {
      navigate(-1);
    } else if (e.key === "ArrowRight") {
      navigate(1);
    }
  });
}

function renderDimensionCards() {
  els.scoreSection.innerHTML = "";
  for (const dim of DIMENSIONS) {
    const node = els.dimensionTemplate.content.firstElementChild.cloneNode(true);
    node.dataset.dimensionKey = dim.key;
    node.querySelector(".dimension-title").textContent = dim.label;
    const scoreGroup = node.querySelector(".score-group");
    for (let score = 1; score <= 5; score += 1) {
      const label = document.createElement("label");
      label.className = "score-option";
      const radio = document.createElement("input");
      radio.type = "radio";
      radio.name = `score_${dim.key}`;
      radio.value = String(score);
      label.appendChild(radio);
      label.append(String(score));
      scoreGroup.appendChild(label);
    }
    els.scoreSection.appendChild(node);
  }
}

async function onLoadFiguresFile(event) {
  const file = event.target.files?.[0];
  if (!file) return;
  const text = await file.text();
  const records = parseJsonl(text)
    .filter((x) => x.figure_id && x.paper_id)
    .map(normalizeFigureRecord);
  if (records.length === 0) {
    refreshStatus("加载失败：未解析到有效 figure 记录");
    return;
  }
  state.figures = records;
  state.currentIndex = Math.min(state.currentIndex, records.length - 1);
  renderCurrentFigure();
  refreshStatus(`已加载 ${records.length} 条 figure`);
  persistLocalState();
}

async function onImportAnnotations(event) {
  const file = event.target.files?.[0];
  if (!file) return;
  const text = await file.text();
  const records = parseJsonl(text).filter((x) => x.figure_id && x.paper_id);
  let count = 0;
  for (const record of records) {
    state.annotations.set(figureKey(record.paper_id, record.figure_id), record);
    count += 1;
  }
  if (state.figures.length > 0) {
    renderCurrentFigure();
  }
  refreshStatus(`已导入 ${count} 条标注`);
  persistLocalState();
}

function navigate(step) {
  if (!state.figures.length) return;
  const beforeSave = collectCurrentForm();
  if (beforeSave.ok) {
    const rec = beforeSave.record;
    state.annotations.set(figureKey(rec.paper_id, rec.figure_id), rec);
  }
  const next = state.currentIndex + step;
  if (next < 0 || next >= state.figures.length) return;
  state.currentIndex = next;
  renderCurrentFigure();
  persistLocalState();
}

function renderCurrentFigure() {
  if (!state.figures.length) return;
  const fig = state.figures[state.currentIndex];
  const key = figureKey(fig.paper_id, fig.figure_id);
  const existing = state.annotations.get(key);

  els.sampleMeta.textContent = [
    `索引: ${state.currentIndex + 1}/${state.figures.length}`,
    `paper_id: ${fig.paper_id}`,
    `figure_id: ${fig.figure_id}`,
    `figure_type: ${fig.figure_type || "N/A"}`,
    `section_title: ${fig.section_title || "N/A"}`,
  ].join("\n");

  setFigureImage(fig.figure_image_path);
  els.captionText.textContent = fig.caption_text || "(空)";
  els.paragraphsText.textContent = (fig.citing_paragraphs || []).length
    ? fig.citing_paragraphs.join("\n\n")
    : "(空)";
  els.nearbyText.textContent = (fig.nearby_context || []).length
    ? fig.nearby_context.join("\n\n")
    : "(空)";

  fillForm(existing || null, fig);
  const completed = state.annotations.size;
  refreshStatus(`正在标注 ${state.currentIndex + 1}/${state.figures.length} | 已保存 ${completed} 条`);
}

function setFigureImage(rawPath) {
  const candidates = [rawPath, `../${rawPath}`, `../../${rawPath}`].filter(Boolean);
  let index = 0;
  els.figureImage.onerror = () => {
    index += 1;
    if (index < candidates.length) {
      els.figureImage.src = candidates[index];
    } else {
      els.figureImage.alt = `图片加载失败: ${rawPath}`;
    }
  };
  els.figureImage.src = candidates[0] || "";
}

function fillForm(annotation, fig) {
  const scores = annotation?.dimension_scores || {};
  const rationales = annotation?.dimension_rationales || {};
  for (const dim of DIMENSIONS) {
    const radios = document.querySelectorAll(`input[name="score_${dim.key}"]`);
    radios.forEach((r) => {
      r.checked = Number(r.value) === Number(scores[dim.key]);
    });
    const card = document.querySelector(`[data-dimension-key="${dim.key}"]`);
    const textarea = card.querySelector(".rationale-input");
    textarea.value = rationales[dim.key] || "";
  }
  els.evidenceList.innerHTML = "";
  const evidences = annotation?.text_evidence_spans || [];
  if (evidences.length === 0) {
    addEvidenceItem("", "caption");
  } else {
    evidences.forEach((ev) => addEvidenceItem(ev.text || "", ev.source || "caption"));
  }

  if ((!fig.citing_paragraphs || fig.citing_paragraphs.length === 0) && !scores.alignment) {
    const alignmentRadio = document.querySelector('input[name="score_alignment"][value="1"]');
    if (alignmentRadio) alignmentRadio.checked = true;
  }
}

function addEvidenceItem(text, source) {
  const node = els.evidenceTemplate.content.firstElementChild.cloneNode(true);
  const sourceEl = node.querySelector(".evidence-source");
  const textEl = node.querySelector(".evidence-text");
  const removeBtn = node.querySelector(".remove-evidence-btn");
  sourceEl.value = source;
  textEl.value = text;
  removeBtn.addEventListener("click", () => {
    node.remove();
    ensureAtLeastOneEvidence();
    persistLocalState();
  });
  sourceEl.addEventListener("change", persistLocalState);
  textEl.addEventListener("input", persistLocalState);
  els.evidenceList.appendChild(node);
}

function ensureAtLeastOneEvidence() {
  if (!els.evidenceList.children.length) {
    addEvidenceItem("", "caption");
  }
}

function collectCurrentForm() {
  const fig = state.figures[state.currentIndex];
  if (!fig) return null;
  const annotator = els.annotatorInput.value.trim();
  if (!annotator) {
    return { ok: false, message: "请先填写标注者 ID" };
  }

  const dimension_scores = {};
  const dimension_rationales = {};

  for (const dim of DIMENSIONS) {
    const checked = document.querySelector(`input[name="score_${dim.key}"]:checked`);
    if (!checked) {
      return { ok: false, message: `请为 ${dim.key} 打分` };
    }
    dimension_scores[dim.key] = Number(checked.value);

    const card = document.querySelector(`[data-dimension-key="${dim.key}"]`);
    const rationale = card.querySelector(".rationale-input").value.trim();
    if (!rationale) {
      return { ok: false, message: `请填写 ${dim.key} 的理由` };
    }
    dimension_rationales[dim.key] = rationale;
  }

  const evidenceNodes = Array.from(els.evidenceList.querySelectorAll(".evidence-item"));
  const text_evidence_spans = evidenceNodes
    .map((node) => ({
      text: node.querySelector(".evidence-text").value.trim(),
      source: node.querySelector(".evidence-source").value,
    }))
    .filter((x) => x.text);

  if (text_evidence_spans.length === 0) {
    return { ok: false, message: "至少需要 1 条文字证据" };
  }

  return {
    ok: true,
    record: {
      figure_id: fig.figure_id,
      paper_id: fig.paper_id,
      annotator,
      dimension_scores,
      dimension_rationales,
      text_evidence_spans,
    },
  };
}

function saveCurrentAnnotation(opts = {}) {
  if (!state.figures.length) {
    return { ok: false, message: "请先加载 figures.jsonl" };
  }
  const result = collectCurrentForm();
  if (!result.ok) return result;
  const rec = result.record;
  state.annotations.set(figureKey(rec.paper_id, rec.figure_id), rec);
  persistLocalState();
  if (!opts.silent) {
    renderCurrentFigure();
  }
  return { ok: true, message: `${rec.paper_id}/${rec.figure_id}` };
}

function onExportAnnotations() {
  if (state.annotations.size === 0) {
    refreshStatus("当前没有可导出的标注");
    return;
  }
  const lines = Array.from(state.annotations.values()).map((x) => JSON.stringify(x));
  const blob = new Blob([lines.join("\n")], { type: "application/json" });
  const ts = new Date().toISOString().replace(/[:.]/g, "-");
  downloadBlob(blob, `annotations_${ts}.jsonl`);
  refreshStatus(`已导出 ${lines.length} 条标注`);
}

function parseJsonl(text) {
  return text
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line) => {
      try {
        return JSON.parse(line);
      } catch (err) {
        return null;
      }
    })
    .filter(Boolean);
}

function normalizeFigureRecord(r) {
  return {
    paper_id: r.paper_id,
    figure_id: r.figure_id,
    figure_image_path: r.figure_image_path || "",
    figure_type: r.figure_type || "",
    caption_text: r.caption_text || "",
    citing_paragraphs: Array.isArray(r.citing_paragraphs) ? r.citing_paragraphs : [],
    section_title: r.section_title || "",
    nearby_context: Array.isArray(r.nearby_context) ? r.nearby_context : [],
  };
}

function figureKey(paperId, figureId) {
  return `${paperId}::${figureId}`;
}

function refreshStatus(message) {
  els.statusText.textContent = message;
}

function downloadBlob(blob, fileName) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = fileName;
  a.click();
  URL.revokeObjectURL(url);
}

function persistLocalState() {
  const cache = {
    annotator: els.annotatorInput.value || "",
    currentIndex: state.currentIndex,
    annotations: Array.from(state.annotations.values()),
  };
  localStorage.setItem("figure_annotation_tool_state_v1", JSON.stringify(cache));
}

function restoreLocalState() {
  const raw = localStorage.getItem("figure_annotation_tool_state_v1");
  if (!raw) return;
  try {
    const parsed = JSON.parse(raw);
    els.annotatorInput.value = parsed.annotator || "";
    const annotations = Array.isArray(parsed.annotations) ? parsed.annotations : [];
    for (const a of annotations) {
      if (a.paper_id && a.figure_id) {
        state.annotations.set(figureKey(a.paper_id, a.figure_id), a);
      }
    }
    state.currentIndex = Number.isInteger(parsed.currentIndex) ? parsed.currentIndex : 0;
  } catch (err) {
    localStorage.removeItem("figure_annotation_tool_state_v1");
  }
}
