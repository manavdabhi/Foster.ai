function setupCamera($, api, errMsg, speak) {
  const view = $('#cam-view'), mode = $('#cam-mode'), toggle = $('#cam-toggle');
  const status = $('#cam-status'), add = $('#cam-add'), record = $('#cam-record');
  const text = $('#cam-text'), canvas = document.createElement('canvas');
  let active = false, pending = false, generation = 0, controller, label, previous;

  function display(value, message) {
    label = value;
    add.disabled = !value;
    $('#cam-prediction').textContent = value || '—';
    status.textContent = message;
  }

  function stop(message = 'Camera off') {
    active = false; pending = false;
    generation++;
    controller?.abort();
    view.srcObject?.getTracks().forEach(track => track.stop());
    view.srcObject = null;
    canvas.width = 0;
    previous = null;
    toggle.textContent = 'Start camera';
    $('#cam-off').style.display = '';
    record.disabled = true;
    display(null, message);
  }

  const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
  async function capture(id) {
    const words = mode.value === 'words';
    record.disabled = true;
    if (words) display(null, 'Sign now…');
    try {
      const body = new FormData();
      for (let i = 0; i < (words ? 14 : 1); i++) {
        if (i) await delay(120);
        if (generation !== id) return;
        const scale = Math.min(1, 640 / Math.max(view.videoWidth, view.videoHeight));
        canvas.width = Math.round(view.videoWidth * scale);
        canvas.height = Math.round(view.videoHeight * scale);
        canvas.getContext('2d').drawImage(view, 0, 0, canvas.width, canvas.height);
        const frame = await new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg', .85));
        if (generation !== id) return;
        body.append('frame', frame, 'camera.jpg');
      }
      if (words) status.textContent = 'Checking sign…';
      const result = await api('/api/webcam/' + mode.value, {
        method: 'POST', body, signal: controller.signal
      });
      if (generation !== id) return;
      if (!result.ok) return stop(errMsg(result));
      const next = result.data.label;
      if (next && (words || next === previous)) {
        display(next, 'Check the prediction before adding it.');
      } else {
        display(null, result.data.message || (words ? 'Try recording again.' : 'Hold the letter steady.'));
      }
      previous = next;
      if (words) record.disabled = false;
      else setTimeout(() => { if (generation === id) capture(id); }, 180);
    } catch {
      if (generation === id) stop('Could not capture the camera. Try restarting it.');
    }
  }

  function configure() {
    generation++;
    controller?.abort();
    controller = new AbortController();
    previous = null;
    const words = mode.value === 'words';
    record.style.display = words ? '' : 'none';
    record.disabled = !active || !words;
    $('#cam-guide').textContent = words
      ? 'Select Record sign and perform one sign in 1.6 seconds. Try drink, eat, fine, no, phone, please, where or yes.'
      : 'Hold a static ASL letter for two readings. J and Z require movement and are unavailable.';
    display(null, active ? (words ? 'Ready to record' : 'Hold a letter steady.') : 'Camera off');
    if (active && !words) capture(generation);
  }

  toggle.onclick = async () => {
    if (active || pending) return stop();
    if (!navigator.mediaDevices?.getUserMedia) return stop('Use localhost or HTTPS in a camera-enabled browser.');
    const id = ++generation;
    pending = true;
    toggle.textContent = 'Cancel';
    display(null, 'Waiting for camera permission…');
    try {
      const stream = await navigator.mediaDevices.getUserMedia({video: {facingMode: 'user'}, audio: false});
      if (generation !== id) return stream.getTracks().forEach(track => track.stop());
      view.srcObject = stream;
      stream.getVideoTracks()[0].onended = () => {
        if (view.srcObject === stream) stop('Camera disconnected.');
      };
      await view.play();
      if (generation !== id) return;
      pending = false;
      active = true;
      toggle.textContent = 'Stop camera';
      $('#cam-off').style.display = 'none';
      configure();
    } catch {
      if (generation === id) stop('Camera unavailable. Check permissions and close other camera apps.');
    }
  };
  mode.onchange = () => {
    if (!active) stop();
    configure();
  };
  record.onclick = () => capture(generation);
  add.onclick = () => {
    if (!label) return;
    text.value += mode.value === 'words' ? (text.value && !/\s$/.test(text.value) ? ' ' : '') + label + ' ' : label;
    previous = null;
    display(null, 'Added to text.');
  };
  $('#cam-clear').onclick = () => { text.value = ''; };
  $('#cam-speak').onclick = () => speak(text.value.trim());
  window.addEventListener('pagehide', () => stop());
  document.addEventListener('visibilitychange', () => { if (document.hidden) stop(); });
  configure();
  return {stop};
}
