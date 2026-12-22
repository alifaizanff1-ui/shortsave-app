const form = document.querySelector('#form');
const input = document.querySelector('#url');
const button = document.querySelector('#submit');
const label = document.querySelector('.button-label');
const status = document.querySelector('#status');
function message(text, kind = '') { status.textContent = text; status.className = `status ${kind}`; }
form.addEventListener('submit', async (event) => {
  event.preventDefault();
  button.disabled = true;
  label.textContent = 'Preparing video...';
  message('Getting your video ready. This may take a moment.');
  try {
    const apiBase = window.SHORTSAVE_API_BASE;
    if (!apiBase || apiBase.includes('YOUR-BACKEND')) throw new Error('Backend URL has not been configured yet. See the deployment guide.');
    const response = await fetch(`${apiBase.replace(/\/$/, '')}/download`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ url: input.value.trim() }) });
    if (!response.ok) throw new Error(await response.text());
    const blob = await response.blob();
    const disposition = response.headers.get('Content-Disposition') || '';
    const match = disposition.match(/filename="([^"]+)"/);
    const link = document.createElement('a');
    const objectUrl = URL.createObjectURL(blob);
    link.href = objectUrl; link.download = match ? match[1] : 'video.mp4';
    document.body.appendChild(link); link.click(); link.remove();
    setTimeout(() => URL.revokeObjectURL(objectUrl), 60000);
    message('Your video is ready. Check your downloads.', 'success');
  } catch (error) { message(error.message || 'Something went wrong. Please try again.', 'error'); }
  finally { button.disabled = false; label.textContent = 'Download video'; }
});
