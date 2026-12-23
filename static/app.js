// Copyright (c) 2026 Pardeep. All rights reserved.
// Connects the JobHub page to the API. Load after the page's own <script>.
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const locationInput = document.querySelectorAll('.search-box input')[1];

function renderJobs(list){
  document.getElementById('jobGrid').innerHTML = list.map(j => {
    const done = appliedJobs.has(j.id);
    const cls = j.type === 'Remote' ? 'remote' : j.type === 'Hybrid' ? 'hybrid' : '';
    return `<div class="job-card">
      <div class="job-head"><div class="company-logo">${esc(j.company.slice(0,2).toUpperCase())}</div>
        <span class="tag ${cls}">${esc(j.type)}</span></div>
      <div><div class="job-title">${esc(j.title)}</div>
        <div class="company-name">${esc(j.company)} • ${esc(j.location)}</div></div>
      <div class="job-meta">${j.tags.map(t => `<span class="tag">${esc(t)}</span>`).join('')}</div>
      <div class="salary">${esc(j.salary)}</div>
      <div class="job-foot"><span class="posted">${new Date(j.created_at + (/Z|\+/.test(j.created_at) ? '' : 'Z')).toLocaleDateString()}</span>
        <button class="apply-btn ${done ? 'applied' : ''}" onclick="openModal(${j.id})">${done ? '✓ Applied' : 'Apply Now'}</button></div>
    </div>`;
  }).join('') || '<p>No jobs found. Try a different search.</p>';
}

async function filterJobs(){
  const params = new URLSearchParams({
    q: document.getElementById('searchInput').value,
    location: locationInput.value,
    type: currentFilter === 'all' ? '' : currentFilter,
    size: 100
  });
  try {
    const res = await fetch('/api/jobs?' + params);
    if (!res.ok) throw new Error();
    jobs.splice(0, jobs.length, ...await res.json());
    renderJobs(jobs);
  } catch {
    document.getElementById('jobGrid').textContent = 'Could not load jobs. Check that the server is running.';
  }
}

async function submitApplication(){
  const id = activeJobId, form = new FormData();
  const file = document.getElementById('appResume').files[0];
  if (!file) return alert('Attach your resume as a PDF.');
  form.append('name', document.getElementById('appName').value.trim());
  form.append('email', document.getElementById('appEmail').value.trim());
  form.append('note', document.getElementById('appNote').value.trim());
  form.append('resume', file);
  try {
    const r = await api(`/jobs/${id}/apply`, {method: 'POST', body: form});
    appliedJobs.add(id); closeModal(); renderJobs(jobs);
    ['appName','appEmail','appResume','appNote'].forEach(x => document.getElementById(x).value = '');
    if (role === 'seeker') await send('/me/applications', {code: r.code}).catch(() => {});
    prompt('Application submitted. Save this tracking code:', r.code);
  } catch (e) { alert(e.message); }
}

// real numbers instead of the sample stats
fetch('/api/stats').then(r => r.json()).then(s => {
  const boxes = document.querySelectorAll('.stat');
  [s.jobs, s.companies, s.candidates].forEach((n, i) => boxes[i].querySelector('h3').textContent = n);
  boxes[3]?.remove();
});


let token = null, role = null;
async function api(path, opt = {}){
  opt.headers = {...opt.headers, ...(token && {Authorization: 'Bearer ' + token})};
  const r = await fetch('/api' + path, opt);
  if (!r.ok) {
    const d = (await r.json().catch(() => ({}))).detail;
    throw new Error(typeof d === 'string' ? d : 'Check the details you entered.');
  }
  return r.status === 204 ? null : r.blob && r.headers.get('content-type').includes('pdf') ? r.blob() : r.json();
}
const send = (path, body, method = 'POST') => api(path, {method, headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});

document.body.insertAdjacentHTML('beforeend', '<div class="modal-overlay" id="panel"><div class="modal" style="max-width:640px;max-height:90vh;overflow:auto"><div id="panelBody"></div><div class="modal-actions"><button class="btn btn-outline" onclick="panel.classList.remove(\'show\')">Close</button></div></div></div>');
const panel = document.getElementById('panel');
function show(html){ document.getElementById('panelBody').innerHTML = html; panel.classList.add('show'); }
const val = id => document.getElementById(id).value.trim();
const run = async fn => { try { await fn(); } catch (e) { alert(e.message); } };

function loginView(){
  if (token) return dashboard();
  show(`<h3>Employer login</h3><label>Email</label><input id="em" type="email"><label>Password (8+ characters)</label><input id="pw" type="password">
    <label>Company name (only to register)</label><input id="co">
    <div class="modal-actions"><button class="btn btn-primary" onclick="run(login)">Login</button><button class="btn btn-outline" onclick="run(register)">Register</button></div>`);
}
async function register(){ alert((await send('/auth/register', {email: val('em'), password: val('pw'), company: val('co')})).message); }
async function login(){
  const r = await api('/auth/login', {method: 'POST', body: new URLSearchParams({username: val('em'), password: val('pw')})});
  token = r.access_token; role = r.role; await dashboard();
}
async function dashboard(){
  if (role === 'admin') {
    const list = await api('/admin/pending');
    return show('<h3>Companies waiting for approval</h3>' + (list.map(c => `<p>${esc(c.company)} (${esc(c.email)}) <button class="apply-btn" onclick="run(() => approve(${c.id}))">Approve</button></p>`).join('') || '<p>None pending.</p>'));
  }
  const mine = await api('/my/jobs');
  show(`<h3>Your jobs</h3>${mine.map(j => `<p>${esc(j.title)} <button class="apply-btn" onclick="run(() => applicants(${j.id}))">Applicants</button> <button class="btn btn-outline" onclick="run(() => removeJob(${j.id}))">Delete</button></p>`).join('') || '<p>No jobs yet.</p>'}
    <h3>Post a job</h3><label>Title</label><input id="jt"><label>Location</label><input id="jl"><label>Type</label><select id="jy"><option>Remote</option><option>Hybrid</option><option>On-site</option></select>
    <label>Salary</label><input id="js"><label>Skills (comma separated)</label><input id="jg"><div class="modal-actions"><button class="btn btn-primary" onclick="run(postJob)">Post job</button></div>`);
}
async function approve(id){ await api('/admin/approve/' + id, {method: 'POST'}); await dashboard(); filterJobs(); }
async function postJob(){
  await send('/jobs', {title: val('jt'), location: val('jl'), type: val('jy'), salary: val('js'), tags: val('jg').split(',').map(t => t.trim()).filter(Boolean)});
  await dashboard(); filterJobs();
}
async function removeJob(id){ if (!confirm('Delete this job and its applications?')) return; await api('/jobs/' + id, {method: 'DELETE'}); await dashboard(); filterJobs(); }
async function applicants(id){
  const list = await api(`/jobs/${id}/applications`);
  show('<h3>Applicants</h3>' + (list.map(a => `<p><b>${esc(a.name)}</b> (${esc(a.email)}): ${a.status}<br>${esc(a.note)}<br><button class="btn btn-outline" onclick="run(() => resume(${a.id}))">Resume</button> ${a.next.map(n => `<button class="apply-btn" onclick="run(() => move(${a.id}, '${n}', ${id}))">${n}</button>`).join(' ')}</p>`).join('') || '<p>No applications yet.</p>') + '<button class="btn btn-outline" onclick="run(dashboard)">Back</button>');
}
async function move(appId, status, jobId){ await send('/applications/' + appId, {status}, 'PATCH'); await applicants(jobId); }
async function resume(id){
  const link = document.createElement('a');
  link.href = URL.createObjectURL(await api(`/applications/${id}/resume`)); link.download = 'resume.pdf'; link.click();
}
async function trackApplication(){
  const code = prompt('Enter your tracking code');
  if (code) await run(async () => { const r = await api('/track/' + encodeURIComponent(code.trim())); alert(`${r.job}: ${r.status}`); });
}

const [loginBtn, postBtn] = document.querySelectorAll('.nav-actions .btn');
loginBtn.onclick = postBtn.onclick = () => run(loginView);
const links = document.querySelectorAll('.nav-links a');
links[2].textContent = 'Track application'; links[2].onclick = e => { e.preventDefault(); trackApplication(); };
links[3].onclick = e => { e.preventDefault(); run(loginView); };
links[1].parentElement.remove();
Object.assign(document.getElementById('appResume'), {type: 'file', accept: 'application/pdf'});
document.getElementById('appResume').previousElementSibling.textContent = 'Resume (PDF, up to 2 MB)';
filterJobs();

const saved = JSON.parse(localStorage.getItem('jh') || 'null');
if (saved) { token = saved.token; role = saved.role; }
const go = url => e => { e.preventDefault(); location.href = url; };
loginBtn.onclick = links[2].onclick = go('/job-seeker');
postBtn.onclick = links[3].onclick = go('/employer');
if (saved && role !== 'seeker' && location.search === '?dash') run(dashboard);

const out = document.createElement('button');
out.id = 'jh-logout'; out.className = 'btn btn-primary'; out.textContent = 'Logout';
out.onclick = () => { localStorage.removeItem('jh'); location.href = '/'; };
if (localStorage.getItem('jh')) panel.querySelector('.modal-actions').appendChild(out);
