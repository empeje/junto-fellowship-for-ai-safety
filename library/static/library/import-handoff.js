(() => {
  const form = document.querySelector('#handoff-editor');
  const panel = document.querySelector('#local-handoff-import');
  const button = document.querySelector('#fill-local-handoff');
  const status = document.querySelector('#local-handoff-status');
  const fields = {
    title: 'title',
    audience: 'audience',
    outcome: 'outcome',
    artifact: 'artifact',
    instructions: 'instructions',
    evidence: 'evidence',
    limitations: 'limitations',
    nextStep: 'next_step',
  };

  let draft;
  try {
    draft = JSON.parse(window.localStorage.getItem('junto-fellowship:project-handoff:v1'));
  } catch {
    return;
  }
  if (!draft || !Object.keys(fields).some(key => typeof draft[key] === 'string' && draft[key].trim())) return;

  panel.hidden = false;
  button.addEventListener('click', () => {
    let copied = 0;
    for (const [source, destination] of Object.entries(fields)) {
      const field = form.elements.namedItem(destination);
      if (typeof draft[source] === 'string' && draft[source].trim() && !field.value.trim()) {
        field.value = draft[source];
        copied += 1;
      }
    }
    status.textContent = copied ? 'Draft copied. Review it and save your handoff.' : 'There are no empty handoff fields to fill.';
  });
})();
