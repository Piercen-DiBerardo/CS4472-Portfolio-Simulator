document.querySelector('#analyze').addEventListener('submit', async event => {
  event.preventDefault();
  const status = document.querySelector('#status');
  status.textContent = 'Calculating…';
  try {
    const payload = JSON.parse(document.querySelector('#payload').value);
    const response = await fetch('/api/analyze', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)});
    document.querySelector('#result').textContent = JSON.stringify(await response.json(), null, 2);
    status.textContent = response.ok ? 'Analysis complete.' : 'Please correct the request.';
  } catch (error) { status.textContent = error.message; }
});
