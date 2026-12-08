"use strict";

const storageKey = "junto-fellowship:project-handoff:v1";
const sections = [
  ["audience", "Who it’s for"],
  ["outcome", "What we built or found"],
  ["artifact", "Where to find it"],
  ["instructions", "How to try it"],
  ["evidence", "Evidence of use"],
  ["limitations", "What’s still open"],
  ["nextStep", "How to carry it forward"],
];

const example = {
  title: "Model card review checklist",
  audience: "Release reviewers checking model cards.",
  outcome: "A short checklist with prompts for intended use, evaluation coverage, and known failure cases.",
  artifact: "model-card-checklist.md",
  instructions: "Apply the checklist to one public model card. For each item, record the exact text that supports it or mark the item as missing.",
  evidence: "In this fictional example, a reviewer tried two cards and flagged unclear guidance for linked evaluation reports.",
  limitations: "The checklist checks what a card documents. Judging whether the evaluations are sufficient requires a separate review.",
  nextStep: "Add an example for linked evaluation reports, then try the revised checklist on two more cards.",
};

const form = document.querySelector("#handoff-form");
const fields = Array.from(form.querySelectorAll("[name]"));
const noteTitle = document.querySelector("#note-title");
const noteSections = document.querySelector("#note-sections");
const emptyPreview = document.querySelector("#empty-preview");
const exampleButton = document.querySelector("#load-example");
const clearButton = document.querySelector("#clear-draft");
const downloadButton = document.querySelector("#download-note");
const storageNote = document.querySelector("#storage-note");
const actionStatus = document.querySelector("#action-status");

function fillDraft(draft) {
  for (const field of fields) {
    field.value = typeof draft[field.name] === "string" ? draft[field.name] : "";
  }
}

function readDraft() {
  return Object.fromEntries(fields.map((field) => [field.name, field.value]));
}

function noteContent(draft) {
  const details = sections
    .map(([name, heading]) => [heading, draft[name].trim()])
    .filter(([, text]) => text);
  return { title: draft.title.trim(), details };
}

function render(draft) {
  const { title, details } = noteContent(draft);
  const hasContent = Boolean(title || details.length);
  noteTitle.textContent = title || "Project handoff";
  emptyPreview.hidden = hasContent;
  clearButton.disabled = !hasContent;
  downloadButton.disabled = !hasContent;

  const blocks = details.map(([heading, text]) => {
    const section = document.createElement("section");
    const label = document.createElement("h4");
    const body = document.createElement("p");
    label.textContent = heading;
    body.textContent = text;
    section.append(label, body);
    return section;
  });
  noteSections.replaceChildren(...blocks);
}

function saveDraft(draft) {
  try {
    if (Object.values(draft).some((value) => value.trim())) {
      localStorage.setItem(storageKey, JSON.stringify(draft));
    } else {
      localStorage.removeItem(storageKey);
    }
    storageNote.textContent = "Drafts are saved in this browser.";
  } catch {
    storageNote.textContent = "Browser storage is unavailable. Download your note to keep a copy.";
  }
}

function updateDraft() {
  const draft = readDraft();
  render(draft);
  saveDraft(draft);
}

function escapeHtml(text) {
  return text.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
}

function downloadNote() {
  const { title, details } = noteContent(readDraft());
  const heading = escapeHtml(title || "Project handoff").replace(/[\\`*_\[\]#]/g, "\\$&");
  const blocks = details.map(([label, text]) => `## ${label}\n\n${escapeHtml(text)}`);
  const markdown = [`# ${heading}`, ...blocks].join("\n\n") + "\n";
  const slug = title.toLowerCase().replace(/[^a-z0-9]+/g, "-").slice(0, 72).replace(/^-|-$/g, "");
  const url = URL.createObjectURL(new Blob([markdown], { type: "text/markdown;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = `${slug || "project-handoff"}.md`;
  document.body.append(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  actionStatus.textContent = "Markdown download started.";
}

try {
  fillDraft(JSON.parse(localStorage.getItem(storageKey)) ?? {});
} catch {
  storageNote.textContent = "The saved draft could not be restored. Download your note to keep a copy.";
}
render(readDraft());
exampleButton.disabled = false;

form.addEventListener("submit", (event) => event.preventDefault());
form.addEventListener("input", () => {
  actionStatus.textContent = "";
  updateDraft();
});
exampleButton.addEventListener("click", () => {
  if (!clearButton.disabled && !window.confirm("Replace your current draft with the example?")) return;
  fillDraft(example);
  updateDraft();
  actionStatus.textContent = "Fictional example loaded.";
  fields[0].focus();
});
clearButton.addEventListener("click", () => {
  if (!window.confirm("Clear the draft saved in this browser?")) return;
  fillDraft({});
  updateDraft();
  actionStatus.textContent = "Draft cleared.";
  fields[0].focus();
});
downloadButton.addEventListener("click", downloadNote);
