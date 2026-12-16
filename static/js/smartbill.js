(function () {
  "use strict";

  // Theme initialization (Light / Dark Mode)
  const htmlEl = document.documentElement;
  const savedTheme = localStorage.getItem("smartbill_theme") || "light";
  htmlEl.setAttribute("data-bs-theme", savedTheme);

  function syncThemeIcon(theme) {
    const icon = document.getElementById("themeToggleIcon");
    if (!icon) return;
    icon.className = theme === "dark" ? "bi bi-sun-fill" : "bi bi-moon-stars-fill";
  }

  document.addEventListener("DOMContentLoaded", function () {
    syncThemeIcon(htmlEl.getAttribute("data-bs-theme"));

    const themeBtn = document.getElementById("themeToggleBtn");
    if (themeBtn) {
      themeBtn.addEventListener("click", function () {
        const next = htmlEl.getAttribute("data-bs-theme") === "dark" ? "light" : "dark";
        htmlEl.setAttribute("data-bs-theme", next);
        localStorage.setItem("smartbill_theme", next);
        syncThemeIcon(next);
        window.dispatchEvent(new CustomEvent("smartbill:themeChanged", { detail: { theme: next } }));
      });
    }

    // Mobile sidebar toggle
    const sidebar = document.getElementById("sbSidebar");
    const backdrop = document.getElementById("sbSidebarBackdrop");
    const toggleBtn = document.getElementById("sidebarToggleBtn");

    function closeSidebar() {
      sidebar && sidebar.classList.remove("open");
      backdrop && backdrop.classList.remove("show");
    }

    if (toggleBtn && sidebar) {
      toggleBtn.addEventListener("click", function () {
        sidebar.classList.toggle("open");
        backdrop && backdrop.classList.toggle("show");
      });
    }
    if (backdrop) {
      backdrop.addEventListener("click", closeSidebar);
    }

    // Auto-show loading indicator on standard non-AJAX forms with data-loading
    document.querySelectorAll("form[data-loading='true']").forEach(function (form) {
      form.addEventListener("submit", function () {
        window.SmartBill.showLoading();
      });
    });
  });

  window.SmartBill = {
    getCsrfToken: function () {
      const meta = document.querySelector("meta[name='csrf-token']");
      return meta ? meta.getAttribute("content") : "";
    },
    showLoading: function () {
      const ov = document.getElementById("sb-loading-overlay");
      if (ov) ov.classList.add("show");
    },
    hideLoading: function () {
      const ov = document.getElementById("sb-loading-overlay");
      if (ov) ov.classList.remove("show");
    },
    toast: function (message, type = "success") {
      const container = document.getElementById("sbToastContainer");
      if (!container) {
        alert(message);
        return;
      }
      const bgMap = {
        success: "text-bg-success",
        danger: "text-bg-danger",
        warning: "text-bg-warning",
        info: "text-bg-info",
      };
      const el = document.createElement("div");
      el.className = `toast align-items-center ${bgMap[type] || "text-bg-primary"} border-0`;
      el.setAttribute("role", "alert");
      el.innerHTML = `
        <div class="d-flex">
          <div class="toast-body fw-medium">${message}</div>
          <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
        </div>`;
      container.appendChild(el);
      const toast = new bootstrap.Toast(el, { delay: 4500 });
      toast.show();
      el.addEventListener("hidden.bs.toast", () => el.remove());
    },
    formatINR: function (amount) {
      const n = Number(amount || 0);
      return "₹" + n.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    },
  };
})();
