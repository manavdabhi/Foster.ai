function setupCamera($, api, errMsg, speak) {
  const view = $('#cam-view'), toggle = $('#cam-toggle');
  const status = $('#cam-status'), add = $('#cam-add'), record = $('#cam-record');
  const text = $('#cam-text'), canvas = document.createElement('canvas');
  let active = false, pending = false, generation = 0, controller, label, previous;

  let mode = 'letters';
  const overlay = $('#cam-overlay'), lines = $('#cam-lines'), cue = $('#cam-cue');
  const preview = document.createElement('canvas');
  const paths = [[0,1,2,3,4], [0,5,6,7,8], [5,9,10,11,12],
                 [9,13,14,15,16], [13,17,18,19,20], [17,0]];

  function draw(hands = []) {
    overlay.width = view.videoWidth || 640;
    overlay.height = view.videoHeight || 480;
    if (!lines.checked) return;
    const ctx = overlay.getContext('2d');
    const unit = Math.max(overlay.width, overlay.height) / 640;
    ctx.lineWidth = 3 * unit;
    ctx.lineCap = 'round';
    ctx.shadowColor = '#052728';
    ctx.shadowBlur = 4 * unit;
    for (const hand of hands) {
      const points = hand.map(([x, y]) => [x * overlay.width, y * overlay.height]);
      ctx.strokeStyle = '#43ffbe';
      ctx.beginPath();
      for (const path of paths) {
        ctx.moveTo(...points[path[0]]);
        for (const index of path.slice(1)) ctx.lineTo(...points[index]);
      }
      ctx.stroke();
      for (const [x, y] of points) {
        ctx.beginPath();
        ctx.arc(x, y, 4 * unit, 0, Math.PI * 2);
        ctx.fillStyle = '#fff';
        ctx.fill();
      }
    }
  }

  function snapshot(target) {
    const scale = Math.min(1, 640 / Math.max(view.videoWidth, view.videoHeight));
    target.width = Math.round(view.videoWidth * scale);
    target.height = Math.round(view.videoHeight * scale);
    target.getContext('2d').drawImage(view, 0, 0, target.width, target.height);
    return new Promise(resolve => target.toBlob(resolve, 'image/jpeg', .85));
  }

  async function track(id) {
    if (generation !== id) return;
    if (lines.checked) {
      const frame = await snapshot(preview);
      if (generation !== id) return;
      if (frame) {
        const body = new FormData();
        body.append('frame', frame, 'preview.jpg');
        const result = await api('/api/webcam/track', {method: 'POST', body, signal: controller.signal});
        if (generation !== id) return;
        draw(result.data.landmarks);
      }
    }
    setTimeout(() => track(id), 80);
  }
  lines.onchange = () => draw();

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
    canvas.width = preview.width = overlay.width = 0;
    cue.style.display = 'none';
    previous = null;
    toggle.textContent = 'Start camera';
    $('#cam-off').style.display = '';
    record.disabled = true;
    display(null, message);
  }

  const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
  async function capture(id) {
    const words = mode === 'words';
    record.disabled = true;
    if (words) {
      display(null, 'Get ready…');
      cue.style.display = 'block';
      cue.textContent = 'Get ready…';
      await delay(900);
      if (generation !== id) return;
      cue.textContent = '● Sign now';
      status.textContent = 'Recording one sign…';
    }
    try {
      const body = new FormData();
      for (let i = 0; i < (words ? 14 : 1); i++) {
        if (i) await delay(120);
        if (generation !== id) return;
        const frame = await snapshot(canvas);
        if (generation !== id) return;
        body.append('frame', frame, 'camera.jpg');
      }
      if (words) {
        cue.style.display = 'none';
        status.textContent = 'Checking sign…';
      }
      const result = await api('/api/webcam/' + mode, {
        method: 'POST', body, signal: controller.signal
      });
      if (generation !== id) return;
      if (!result.ok) return stop(errMsg(result));
      if (!words) draw(result.data.landmarks);
      const next = result.data.label;
      if (next && (words || next === previous)) {
        display(next, 'Check the prediction before adding it.');
      } else {
        display(null, result.data.message || (words ? 'Try recording again.' : 'Hold the letter steady.'));
      }
      previous = next;
      if (words) record.disabled = false;
      else setTimeout(() => { if (generation === id) capture(id); }, 80);
    } catch {
      if (generation === id) stop('Could not capture the camera. Try restarting it.');
    }
  }

  function configure() {
    generation++;
    controller?.abort();
    controller = new AbortController();
    previous = null;
    const words = mode === 'words';
    cue.style.display = 'none';
    overlay.width = 0;
    $('#cam-list').style.display = words ? '' : 'none';
    for (const name of ['letters', 'words']) {
      const button = $('#cam-' + name);
      button.className = mode === name ? 'btn-primary' : 'btn-secondary';
      button.setAttribute('aria-pressed', String(mode === name));
      button.onclick = () => {
        if (mode === name) return;
        mode = name;
        if (pending) stop();
        configure();
      };
    }
    record.style.display = words ? '' : 'none';
    record.disabled = !active || !words;
    $('#cam-guide').textContent = words
      ? 'Select Record sign. When you see “Sign now”, perform one sign in about 1.6 seconds. Keep both hands visible for two-handed signs.'
      : 'Hold one letter steady until it appears. Choose Add to text to keep it. J and Z require motion and are unavailable.';
    display(null, active ? (words ? 'Ready to record' : 'Hold a letter steady.') : 'Camera off');
    if (active && words) track(generation);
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
  $('#cam-space').onclick = () => { text.value += ' '; };
  record.onclick = () => capture(generation);
  add.onclick = () => {
    if (!label) return;
    text.value += mode === 'words' ? (text.value && !/\s$/.test(text.value) ? ' ' : '') + label + ' ' : label;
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
