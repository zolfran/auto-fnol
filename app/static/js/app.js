"use strict";

const STEPS = 6;
let currentStep = 0;

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

const FIELD_LABELS = {
  policy_number: "Policy #", first_name: "First name", last_name: "Last name",
  email: "Email", phone: "Phone",
  vehicle_year: "Year", vehicle_make: "Make", vehicle_model: "Model",
  vehicle_plate: "Plate", vehicle_vin: "VIN",
  incident_date: "Date of loss", incident_time: "Time", incident_type: "Type",
  incident_location: "Location", incident_description: "Description",
  police_report_number: "Police report #", injuries: "Injuries",
  other_party_name: "Name", other_party_phone: "Phone",
  other_party_insurer: "Insurer", other_party_policy: "Policy #",
  other_party_plate: "Plate",
  damage_severity: "Severity", vehicle_drivable: "Drivable",
};

/* ---------------- Navigation between views ---------------- */
$$(".nav-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    $$(".nav-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    const view = btn.dataset.view;
    $$(".view").forEach((v) => v.classList.remove("active"));
    $("#view-" + view).classList.add("active");
    if (view === "dashboard") loadClaims();
  });
});

/* ---------------- Wizard ---------------- */
function showStep(n) {
  currentStep = n;
  $$("#fnol-form .step").forEach((f) => f.classList.toggle("active", +f.dataset.step === n));
  $$(".stepper-item").forEach((s) => {
    const step = +s.dataset.step;
    s.classList.toggle("active", step === n);
    s.classList.toggle("done", step < n);
  });
  $("#btn-prev").disabled = n === 0;
  const isLast = n === STEPS - 1;
  $("#btn-next").classList.toggle("hidden", isLast);
  $("#btn-submit").classList.toggle("hidden", !isLast);
  $("#form-error").textContent = "";
  if (isLast) buildReview();
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function validateStep(n) {
  const step = $(`#fnol-form .step[data-step="${n}"]`);
  const requireds = Array.from(step.querySelectorAll("[required]"));
  for (const el of requireds) {
    if (!el.value.trim()) {
      el.focus();
      $("#form-error").textContent = `Please fill in "${FIELD_LABELS[el.name] || el.name}".`;
      return false;
    }
  }
  // Basic email check on step 0
  const email = step.querySelector('input[name="email"]');
  if (email && email.value.trim()) {
    const v = email.value.trim();
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v)) {
      email.focus();
      $("#form-error").textContent = "Please enter a valid email address.";
      return false;
    }
  }
  return true;
}

$("#btn-next").addEventListener("click", () => {
  if (validateStep(currentStep)) showStep(Math.min(currentStep + 1, STEPS - 1));
});
$("#btn-prev").addEventListener("click", () => showStep(Math.max(currentStep - 1, 0)));

$$(".stepper-item").forEach((item) => {
  item.addEventListener("click", () => {
    const target = +item.dataset.step;
    if (target <= currentStep) { showStep(target); return; }
    for (let s = currentStep; s < target; s++) {
      if (!validateStep(s)) { showStep(s); return; }
    }
    showStep(target);
  });
});

function formValues() {
  const form = $("#fnol-form");
  const data = {};
  Array.from(form.elements).forEach((el) => {
    if (!el.name) return;
    if (el.type === "checkbox") data[el.name] = el.checked;
    else if (el.type === "file") return;
    else data[el.name] = el.value.trim();
  });
  return data;
}

function buildReview() {
  const d = formValues();
  const sections = [
    ["Policyholder", ["policy_number", "first_name", "last_name", "email", "phone"]],
    ["Vehicle", ["vehicle_year", "vehicle_make", "vehicle_model", "vehicle_plate", "vehicle_vin"]],
    ["Incident", ["incident_date", "incident_time", "incident_type", "incident_location", "incident_description", "police_report_number", "injuries"]],
    ["Other Party", ["other_party_name", "other_party_phone", "other_party_insurer", "other_party_policy", "other_party_plate"]],
    ["Damage", ["damage_severity", "vehicle_drivable"]],
  ];
  let html = "";
  for (const [title, fields] of sections) {
    html += `<div class="r-section">${title}</div>`;
    for (const f of fields) {
      let val = d[f];
      if (typeof val === "boolean") val = val ? "Yes" : "No";
      if (val === undefined || val === "") val = "—";
      html += `<div class="r-item"><span>${FIELD_LABELS[f]}:</span> ${escapeHtml(String(val))}</div>`;
    }
  }
  const files = $('input[name="photos"]').files;
  html += `<div class="r-section">Photos</div><div class="r-item">${files.length} file(s) selected</div>`;
  $("#review").innerHTML = html;
}

/* ---------------- Submit ---------------- */
$("#fnol-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (!validateStep(0)) { showStep(0); return; }
  if (!validateStep(2)) { showStep(2); return; }

  const btn = $("#btn-submit");
  btn.disabled = true;
  btn.textContent = "Submitting...";

  const fd = new FormData();
  const data = formValues();
  Object.entries(data).forEach(([k, v]) => {
    fd.append(k, typeof v === "boolean" ? (v ? "1" : "0") : v);
  });
  const files = $('input[name="photos"]').files;
  for (const f of files) fd.append("photos", f);

  try {
    const res = await fetch("/api/claims", { method: "POST", body: fd });
    const body = await res.json();
    if (!res.ok) {
      $("#form-error").textContent = (body.details || ["Submission failed"]).join(", ");
      return;
    }
    $("#new-claim-number").textContent = body.claim_number;
    $("#success-overlay").classList.add("active");
    $("#fnol-form").reset();
    showStep(0);
  } catch (err) {
    $("#form-error").textContent = "Network error. Please try again.";
  } finally {
    btn.disabled = false;
    btn.textContent = "Submit Claim";
  }
});

$("#success-close").addEventListener("click", () => {
  $("#success-overlay").classList.remove("active");
});

/* ---------------- Dashboard ---------------- */
let allClaims = [];

async function loadClaims() {
  try {
    const res = await fetch("/api/claims");
    allClaims = await res.json();
    renderClaims();
  } catch (e) {
    $("#claims-body").innerHTML = "";
    $("#empty-state").style.display = "block";
    $("#empty-state").textContent = "Could not load claims.";
  }
}

function renderClaims() {
  const q = $("#search").value.trim().toLowerCase();
  const rows = allClaims.filter((c) => {
    if (!q) return true;
    return [c.claim_number, c.first_name, c.last_name, c.policy_number]
      .join(" ").toLowerCase().includes(q);
  });
  const body = $("#claims-body");
  if (rows.length === 0) {
    body.innerHTML = "";
    $("#empty-state").style.display = "block";
    $("#empty-state").textContent = allClaims.length === 0
      ? 'No claims yet. File your first claim from the "Report a Claim" tab.'
      : "No claims match your search.";
    return;
  }
  $("#empty-state").style.display = "none";
  body.innerHTML = rows.map((c) => `
    <tr>
      <td><strong>${escapeHtml(c.claim_number)}</strong></td>
      <td>${escapeHtml(c.first_name)} ${escapeHtml(c.last_name)}</td>
      <td>${escapeHtml(c.policy_number)}</td>
      <td>${escapeHtml(c.incident_date || "")}</td>
      <td>${escapeHtml(c.incident_type || "—")}</td>
      <td>${escapeHtml(c.damage_severity || "—")}</td>
      <td><span class="badge" data-s="${escapeHtml(c.status)}" style="${statusStyle(c.status)}">${escapeHtml(c.status)}</span></td>
      <td><button class="link-btn" data-id="${c.id}">View</button></td>
    </tr>`).join("");
  body.querySelectorAll(".link-btn").forEach((b) =>
    b.addEventListener("click", () => openDetail(+b.dataset.id)));
}

function statusStyle(s) {
  const map = {
    "Submitted": "background:#dbeafe;color:#1e40af;",
    "Under Review": "background:#fef3c7;color:#92400e;",
    "Approved": "background:#dcfce7;color:#166534;",
    "Denied": "background:#fee2e2;color:#991b1b;",
    "Closed": "background:#e2e8f0;color:#475569;",
  };
  return map[s] || "";
}

$("#search").addEventListener("input", renderClaims);
$("#refresh").addEventListener("click", loadClaims);

/* ---------------- Detail modal ---------------- */
async function openDetail(id) {
  const res = await fetch("/api/claims/" + id);
  if (!res.ok) return;
  const c = await res.json();
  renderDetail(c);
  $("#detail-overlay").classList.add("active");
}

function renderDetail(c) {
  const sections = [
    ["Policyholder", ["policy_number", "first_name", "last_name", "email", "phone"]],
    ["Vehicle", ["vehicle_year", "vehicle_make", "vehicle_model", "vehicle_plate", "vehicle_vin"]],
    ["Incident", ["incident_date", "incident_time", "incident_type", "incident_location", "incident_description", "police_report_number", "injuries"]],
    ["Other Party", ["other_party_name", "other_party_phone", "other_party_insurer", "other_party_policy", "other_party_plate"]],
    ["Damage", ["damage_severity", "vehicle_drivable"]],
  ];
  let html = `<h2>${escapeHtml(c.claim_number)}</h2>`;
  html += `<div class="status-row"><strong>Status:</strong>
    <select id="status-select">
      ${["Submitted", "Under Review", "Approved", "Denied", "Closed"]
        .map((s) => `<option ${s === c.status ? "selected" : ""}>${s}</option>`).join("")}
    </select>
    <button class="btn" id="save-status">Update</button></div>`;
  html += `<small>Filed: ${escapeHtml(new Date(c.created_at).toLocaleString())}</small>`;
  html += `<div class="detail-grid">`;
  for (const [title, fields] of sections) {
    html += `<div class="d-section">${title}</div>`;
    for (const f of fields) {
      let val = c[f];
      if (typeof val === "boolean") val = val ? "Yes" : "No";
      if (val === undefined || val === null || val === "") val = "—";
      html += `<div class="d-item"><span>${FIELD_LABELS[f]}:</span> ${escapeHtml(String(val))}</div>`;
    }
  }
  html += `</div>`;
  if (c.photos && c.photos.length) {
    html += `<div class="d-section">Photos</div><div class="photos">`;
    for (const p of c.photos) {
      html += `<a href="/uploads/${encodeURIComponent(p.filename)}" target="_blank"><img src="/uploads/${encodeURIComponent(p.filename)}" alt="${escapeHtml(p.original_name || "")}" /></a>`;
    }
    html += `</div>`;
  }
  $("#detail-content").innerHTML = html;
  $("#save-status").addEventListener("click", async () => {
    const status = $("#status-select").value;
    const r = await fetch(`/api/claims/${c.id}/status`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status }),
    });
    if (r.ok) { await loadClaims(); openDetail(c.id); }
  });
}

$("#detail-close").addEventListener("click", () => $("#detail-overlay").classList.remove("active"));
$$(".overlay").forEach((o) =>
  o.addEventListener("click", (e) => { if (e.target === o) o.classList.remove("active"); }));

/* ---------------- Lookup ---------------- */
$("#lookup-btn").addEventListener("click", doLookup);
$("#lookup-input").addEventListener("keydown", (e) => { if (e.key === "Enter") doLookup(); });

async function doLookup() {
  const num = $("#lookup-input").value.trim();
  const out = $("#lookup-result");
  if (!num) { out.innerHTML = ""; return; }
  const res = await fetch("/api/claims/number/" + encodeURIComponent(num));
  if (!res.ok) {
    out.innerHTML = `<div class="lookup-card">No claim found for <strong>${escapeHtml(num)}</strong>.</div>`;
    return;
  }
  const c = await res.json();
  out.innerHTML = `<div class="lookup-card">
    <h2>${escapeHtml(c.claim_number)}</h2>
    <p><strong>Status:</strong> <span class="badge" style="${statusStyle(c.status)}">${escapeHtml(c.status)}</span></p>
    <p><strong>Policyholder:</strong> ${escapeHtml(c.first_name)} ${escapeHtml(c.last_name)}</p>
    <p><strong>Loss date:</strong> ${escapeHtml(c.incident_date || "—")}</p>
    <p><strong>Type:</strong> ${escapeHtml(c.incident_type || "—")}</p>
    <p><strong>Filed:</strong> ${escapeHtml(new Date(c.created_at).toLocaleString())}</p>
  </div>`;
}

/* ---------------- utils ---------------- */
function escapeHtml(s) {
  return String(s)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

showStep(0);
