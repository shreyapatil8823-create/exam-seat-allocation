/* SeatPlan front-end helpers (no framework). */
(function () {
  "use strict";
  const $ = (s, root = document) => root.querySelector(s);
  const $$ = (s, root = document) => Array.from(root.querySelectorAll(s));

  // ---- Bootstrap client-side validation + custom rules ----
  $$("form.needs-validation").forEach((form) => {
    form.addEventListener("submit", (ev) => {
      $$("[data-match]", form).forEach((el) => {
        const other = $(el.dataset.match);
        el.setCustomValidity(other && other.value !== el.value ? "mismatch" : "");
      });
      $$("[data-after]", form).forEach((el) => {
        const other = $(el.dataset.after);
        el.setCustomValidity(other && other.value && el.value && el.value <= other.value ? "order" : "");
      });
      if (!form.checkValidity()) {
        ev.preventDefault();
        ev.stopPropagation();
      }
      form.classList.add("was-validated");
    });
  });

  // ---- Confirm dialogs for destructive forms ----
  $$("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (ev) => {
      if (!window.confirm(form.dataset.confirm)) ev.preventDefault();
    });
  });

  // ---- Prevent double submission (duplicate allocation requests) ----
  $$("form").forEach((form) => {
    form.addEventListener("submit", (ev) => {
      if (ev.defaultPrevented) return;
      const btn = form.querySelector("button[data-busy-text]");
      if (btn) {
        setTimeout(() => {
          btn.disabled = true;
          btn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>' + btn.dataset.busyText;
        }, 0);
      }
    });
  });

  // ---- Instant table filter ----
  $$("[data-table-filter]").forEach((input) => {
    const table = $(input.dataset.tableFilter);
    if (!table) return;
    input.addEventListener("input", () => {
      const q = input.value.trim().toLowerCase();
      $$("tbody tr", table).forEach((tr) => {
        tr.classList.toggle("filtered-out", q !== "" && !tr.textContent.toLowerCase().includes(q));
      });
    });
  });

  // ---- Show/hide password ----
  $$("[data-toggle-password]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const input = $(btn.dataset.togglePassword);
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      btn.innerHTML = show ? '<i class="bi bi-eye-slash"></i>' : '<i class="bi bi-eye"></i>';
    });
  });

  // ---- Upper-case inputs (USN, codes) ----
  $$("input.text-uppercase").forEach((el) => {
    el.addEventListener("blur", () => { el.value = el.value.toUpperCase().trim(); });
  });

  // ---- Mobile sidebar ----
  const sidebar = $("#sidebar");
  $$("[data-sidebar-toggle]").forEach((b) => b.addEventListener("click", () => sidebar && sidebar.classList.add("open")));
  $$("[data-sidebar-close]").forEach((b) => b.addEventListener("click", () => sidebar && sidebar.classList.remove("open")));

  // ---- Hall form: live capacity ----
  const capOut = $("#capacityReadout");
  if (capOut) {
    const update = () => {
      const r = parseInt($("#num_rows").value, 10) || 0;
      const c = parseInt($("#num_cols").value, 10) || 0;
      capOut.textContent = r * c + " seats";
    };
    $$("[data-capacity]").forEach((el) => el.addEventListener("input", update));
  }

  // ---- Exam form: suggest title from subject ----
  $$("[data-autoname]").forEach((sel) => {
    const target = $(sel.dataset.autoname);
    sel.addEventListener("change", () => {
      const opt = sel.selectedOptions[0];
      if (target && opt && opt.dataset.name && !target.value.trim()) {
        const type = ($("#exam_type") || {}).value || "SEE";
        target.value = type + " - " + opt.dataset.name;
      }
    });
  });

  // ---- Allocation page: live capacity check ----
  const capBox = $("#capacityCheck");
  if (capBox) {
    const need = parseInt(capBox.dataset.need, 10) || 0;
    const boxes = $$("input[name='hall_ids']");
    const update = () => {
      const free = boxes.filter((b) => b.checked).reduce((s, b) => s + (parseInt(b.dataset.free, 10) || 0), 0);
      if (!need) { capBox.className = "capacity-check"; capBox.textContent = ""; return; }
      const ok = free >= need;
      capBox.className = "capacity-check " + (ok ? "ok" : "short");
      capBox.innerHTML = ok
        ? '<i class="bi bi-check-circle"></i> ' + free + " free seats selected for " + need + " students."
        : '<i class="bi bi-exclamation-triangle"></i> Only ' + free + " free seats for " + need +
          " students — select more halls or allow partial allocation.";
    };
    boxes.forEach((b) => b.addEventListener("change", update));
    update();
  }

  // ---- Dashboard charts (Chart.js loaded only on dashboard) ----
  window.ESA = {
    charts(data) {
      if (!window.Chart) return;
      Chart.defaults.font.family = "Inter, system-ui, sans-serif";
      Chart.defaults.color = "#64748b";
      const examEl = $("#examChart");
      if (examEl && data.exam.length) {
        new Chart(examEl, {
          type: "bar",
          data: {
            labels: data.exam.map((r) => r.subject_code),
            datasets: [
              { label: "Seated", data: data.exam.map((r) => r.allocated), backgroundColor: "#14b8a6", borderRadius: 6, stack: "s" },
              { label: "Not yet seated", data: data.exam.map((r) => Math.max(r.enrolled - r.allocated, 0)), backgroundColor: "#cbd5e1", borderRadius: 6, stack: "s" },
            ],
          },
          options: {
            maintainAspectRatio: false,
            plugins: { legend: { position: "bottom" } },
            scales: { x: { stacked: true, grid: { display: false } }, y: { stacked: true, beginAtZero: true, ticks: { precision: 0 } } },
          },
        });
      }
      const deptEl = $("#deptChart");
      if (deptEl && data.dept.length) {
        new Chart(deptEl, {
          type: "doughnut",
          data: {
            labels: data.dept.map((r) => r.dept_code),
            datasets: [{ data: data.dept.map((r) => r.allocated), backgroundColor: ["#2563eb", "#14b8a6", "#0b1f3a", "#f59e0b", "#7c3aed", "#16a34a"], borderWidth: 2, borderColor: "#fff" }],
          },
          options: { maintainAspectRatio: false, cutout: "62%", plugins: { legend: { position: "bottom" } } },
        });
      }
    },
  };
})();
