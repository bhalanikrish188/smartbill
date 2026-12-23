(function () {
  "use strict";

  function escapeHtml(value) {
    return String(value ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#039;");
  }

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
    if (window.lucide) {
      window.lucide.createIcons({ attrs: { "stroke-width": 1.8 } });
    }

    const appWrapper = document.getElementById("sbAppWrapper");
    const collapseBtn = document.getElementById("sidebarCollapseBtn");
    const collapsed = localStorage.getItem("smartbill_sidebar_collapsed") === "true";
    if (collapsed && appWrapper) {
      appWrapper.classList.add("sb-sidebar-collapsed");
    }
    if (collapseBtn) {
      collapseBtn.addEventListener("click", function () {
        if (!appWrapper) return;
        appWrapper.classList.toggle("sb-sidebar-collapsed");
        const isCollapsed = appWrapper.classList.contains("sb-sidebar-collapsed");
        localStorage.setItem("smartbill_sidebar_collapsed", String(isCollapsed));
        collapseBtn.title = isCollapsed ? "Expand sidebar" : "Collapse sidebar";
        collapseBtn.setAttribute("aria-label", collapseBtn.title);
      });
    }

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

    // Password visibility controls on authentication pages
    document.querySelectorAll("[data-password-toggle]").forEach(function (button) {
      button.addEventListener("click", function () {
        const input = document.getElementById(button.dataset.passwordToggle);
        if (!input) return;
        const reveal = input.type === "password";
        input.type = reveal ? "text" : "password";
        button.setAttribute("aria-label", reveal ? "Hide password" : "Show password");
        button.innerHTML = `<i class="bi ${reveal ? "bi-eye-slash" : "bi-eye"}"></i>`;
      });
    });

    document.querySelectorAll(".sb-nav-group-toggle").forEach(function (button) {
      button.addEventListener("click", function () {
        button.closest(".sb-nav-group").classList.toggle("open");
      });

      // Poll the server-side shop revision so changes made on another device
      // refresh this browser without storing business records in localStorage.
      const syncStatusUrl = "/api/sync/status";
      let syncInFlight = false;
      async function pollSync() {
        if (syncInFlight || document.visibilityState !== "visible") return;
        syncInFlight = true;
        try {
          const response = await fetch(syncStatusUrl, { credentials: "same-origin" });
          if (!response.ok) return;
          const data = await response.json();
          const key = `smartbill_sync_revision_${data.shop_id}`;
          const previous = localStorage.getItem(key);
          if (previous === null) {
            localStorage.setItem(key, String(data.revision));
          } else if (Number(previous) !== Number(data.revision)) {
            localStorage.setItem(key, String(data.revision));
            window.location.reload();
          }
        } finally {
          syncInFlight = false;
        }
      }
      if (document.getElementById("sbSidebar")) {
        pollSync();
        window.setInterval(pollSync, 10000);
      }
    });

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

    document.querySelectorAll(".sb-sidebar a").forEach(function (link) {
      link.addEventListener("click", function () {
        if (window.innerWidth < 992) closeSidebar();
      });
    });

    // Auto-show loading indicator on standard non-AJAX forms with data-loading
    document.querySelectorAll("form[data-loading='true']").forEach(function (form) {
      form.addEventListener("submit", function () {
        window.SmartBill.showLoading();
      });

      const installBanner = document.getElementById("pwaInstallBanner");
      const installBtn = document.getElementById("pwaInstallBtn");
      const installText = document.getElementById("pwaInstallText");
      let deferredInstallPrompt = null;

      window.addEventListener("beforeinstallprompt", function (event) {
        event.preventDefault();
        deferredInstallPrompt = event;
        if (installBanner) installBanner.classList.remove("d-none");
      });

      if (installBtn && installBanner) {
        installBtn.addEventListener("click", async function () {
          if (!deferredInstallPrompt) return;
          deferredInstallPrompt.prompt();
          await deferredInstallPrompt.userChoice;
          deferredInstallPrompt = null;
          installBanner.classList.add("d-none");
        });
      }

      const isIos = /iPad|iPhone|iPod/.test(navigator.userAgent);
      const isStandalone =
        window.navigator.standalone === true ||
        window.matchMedia("(display-mode: standalone)").matches;
      if (isIos && !isStandalone && installBanner && installText && installBtn) {
        installText.textContent = "On iPhone/iPad: open Share, then Add to Home Screen.";
        installBtn.classList.add("d-none");
        installBanner.classList.remove("d-none");
      }

      if ("serviceWorker" in navigator) {
        navigator.serviceWorker.register("/sw.js").catch(function (error) {
          console.warn("SmartBill PWA registration failed.", error);
        });
      }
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
          <div class="toast-body fw-medium"></div>
          <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
        </div>`;
      el.querySelector(".toast-body").textContent = String(message);
      container.appendChild(el);
      const toast = new bootstrap.Toast(el, { delay: 4500 });
      toast.show();
      el.addEventListener("hidden.bs.toast", () => el.remove());
    },
    formatINR: function (amount) {
      const n = Number(amount || 0);
      return "₹" + n.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    },
    escapeHtml: escapeHtml,
  };
})();
