(function () {
  "use strict";

  const cfg = window.BILLING_CONFIG || {};
  let cart = [];
  let appliedCoupon = null;

  function round2(n) {
    return Math.round((Number(n || 0) + Number.EPSILON) * 100) / 100;
  }

  function addProductToCart(product) {
    const availableStock = Number(product.stock_qty || 0);
    const existing = cart.find((item) => item.product_id === product.id);
    const nextQuantity = round2((existing ? existing.quantity : 0) + 1);

    if (availableStock <= 0) {
      window.SmartBill.toast("Stock unavailable for '" + product.name + "'.", "warning");
      return false;
    }

    function escapeHtml(value) {
      return window.SmartBill.escapeHtml(value);
    }
    if (nextQuantity > availableStock) {
      window.SmartBill.toast("Only " + availableStock + " " + (product.unit || "PCS") + " available for '" + product.name + "'.", "warning");
      return false;
    }

    if (existing) {
      existing.quantity = nextQuantity;
    } else {
      cart.push({
        product_id: product.id,
        product_name: product.name,
        sku: product.sku || "",
        unit: product.unit || "PCS",
        quantity: 1,
        unit_price: Number(product.selling_price || 0),
        discount_type: "flat",
        discount_value: 0,
        gst_rate: Number(product.gst_rate || 0),
        max_stock: Number(product.stock_qty || 0),
      });
    }
    renderCart();
    return true;
  }

  function addCustomItem() {
    cart.push({
      product_id: null,
      product_name: "",
      sku: "",
      unit: "PCS",
      quantity: 1,
      unit_price: 0,
      discount_type: "flat",
      discount_value: 0,
      gst_rate: 18,
      max_stock: null,
    });
    renderCart();

    const nameInput = document.querySelector(".item-name[data-idx='" + (cart.length - 1) + "']");
    if (nameInput) {
      nameInput.focus();
      nameInput.select();
    }
  }

  function computeTotals() {
    const supplyType = document.getElementById("supplyTypeSelect").value;
    const billDiscType = document.getElementById("billDiscountType").value;
    const billDiscVal = Math.max(0, Number(document.getElementById("billDiscountValue").value || 0));

    let subtotal = 0;
    let itemDiscountTotal = 0;
    let netSum = 0;

    const preLines = cart.map((item) => {
      const qty = Math.max(0.001, Number(item.quantity || 0));
      const price = Math.max(0, Number(item.unit_price || 0));
      const gross = round2(qty * price);
      let dVal = Math.max(0, Number(item.discount_value || 0));
      let itemDisc = 0;
      if (item.discount_type === "percent") {
        dVal = Math.min(100, dVal);
        itemDisc = round2((gross * dVal) / 100);
      } else {
        itemDisc = Math.min(gross, dVal);
      }
      const net = round2(gross - itemDisc);
      subtotal += gross;
      itemDiscountTotal += itemDisc;
      netSum += net;
      return { item, gross, itemDisc, net };
    });

    let billDiscAmt = 0;
    if (billDiscType === "percent") {
      billDiscAmt = round2((netSum * Math.min(100, billDiscVal)) / 100);
    } else {
      billDiscAmt = Math.min(netSum, billDiscVal);
    }

    let totalTaxable = 0;
    let totalCgst = 0;
    let totalSgst = 0;
    let totalIgst = 0;

    preLines.forEach((line, idx) => {
      let share = 0;
      if (netSum > 0 && billDiscAmt > 0) {
        share = round2((billDiscAmt * line.net) / netSum);
      }
      const taxable = Math.max(0, round2(line.net - share));
      const gst = Math.max(0, Number(line.item.gst_rate || 0));
      let cgst = 0, sgst = 0, igst = 0;
      if (supplyType === "inter_state") {
        igst = round2((taxable * gst) / 100);
      } else {
        cgst = round2((taxable * (gst / 2)) / 100);
        sgst = round2((taxable * (gst / 2)) / 100);
      }
      line.taxable = taxable;
      line.tax = round2(cgst + sgst + igst);
      line.lineTotal = round2(taxable + line.tax);

      totalTaxable += taxable;
      totalCgst += cgst;
      totalSgst += sgst;
      totalIgst += igst;
    });

    const taxTotal = round2(totalCgst + totalSgst + totalIgst);
    const unrounded = round2(totalTaxable + taxTotal);
    let grandTotal = unrounded;
    if (cfg.roundingMode === "nearest") grandTotal = Math.round(unrounded);
    else if (cfg.roundingMode === "up") grandTotal = Math.ceil(unrounded);
    else if (cfg.roundingMode === "down") grandTotal = Math.floor(unrounded);
    const roundOff = round2(grandTotal - unrounded);

    return {
      preLines,
      subtotal: round2(subtotal),
      itemDiscountTotal: round2(itemDiscountTotal),
      billDiscAmt: round2(billDiscAmt),
      totalTaxable: round2(totalTaxable),
      totalCgst: round2(totalCgst),
      totalSgst: round2(totalSgst),
      totalIgst: round2(totalIgst),
      taxTotal,
      roundOff,
      grandTotal,
    };
  }

  function updateCartSummary(summary) {
    document.getElementById("sumSubtotal").textContent = window.SmartBill.formatINR(summary.subtotal);
    document.getElementById("sumItemDisc").textContent = "- " + window.SmartBill.formatINR(summary.itemDiscountTotal);
    document.getElementById("sumBillDisc").textContent = "- " + window.SmartBill.formatINR(summary.billDiscAmt);
    document.getElementById("sumTaxable").textContent = window.SmartBill.formatINR(summary.totalTaxable);
    document.getElementById("sumCgst").textContent = window.SmartBill.formatINR(summary.totalCgst);
    document.getElementById("sumSgst").textContent = window.SmartBill.formatINR(summary.totalSgst);
    document.getElementById("sumIgst").textContent = window.SmartBill.formatINR(summary.totalIgst);
    document.getElementById("sumRoundOff").textContent = window.SmartBill.formatINR(summary.roundOff);
    document.getElementById("sumGrandTotal").textContent = window.SmartBill.formatINR(summary.grandTotal);

    const supplyType = document.getElementById("supplyTypeSelect").value;
    document.getElementById("cgstRow").classList.toggle("d-none", supplyType === "inter_state");
    document.getElementById("sgstRow").classList.toggle("d-none", supplyType === "inter_state");
    document.getElementById("igstRow").classList.toggle("d-none", supplyType !== "inter_state");

    const paidInput = document.getElementById("paidAmountInput");
    if (document.getElementById("autoFullPay").checked && document.getElementById("paymentMethodSelect").value !== "credit") {
      paidInput.value = summary.grandTotal.toFixed(2);
    }
    updateBalancePreview(summary.grandTotal);
  }

  function renderCart() {
    const tbody = document.getElementById("cartItemsBody");
    const emptyState = document.getElementById("cartEmptyRow");
    const summary = computeTotals();

    tbody.innerHTML = "";
    if (cart.length === 0) {
      tbody.appendChild(emptyState);
      emptyState.classList.remove("d-none");
    } else {
      summary.preLines.forEach((line, idx) => {
        const it = line.item;
        const tr = document.createElement("tr");
        tr.innerHTML = `
          <td>
            ${it.product_id
              ? `<div class="fw-semibold small">${escapeHtml(it.product_name)}</div>
                 <div class="text-muted" style="font-size:0.72rem;">${escapeHtml(it.sku)} | Stock: ${it.max_stock ?? "-"} ${escapeHtml(it.unit)}</div>`
              : `<input type="text" class="form-control form-control-sm item-name" data-idx="${idx}" value="${escapeHtml(it.product_name)}" placeholder="Enter item name" />`
            }
          </td>
          <td style="width:92px;">
            <input type="number" step="0.001" min="0.001" class="form-control form-control-sm text-end item-qty" data-idx="${idx}" value="${it.quantity}" />
          </td>
          <td style="width:110px;">
            <input type="number" step="0.01" min="0" class="form-control form-control-sm text-end item-price" data-idx="${idx}" value="${it.unit_price}" />
          </td>
          <td style="width:135px;">
            <div class="input-group input-group-sm">
              <input type="number" step="0.01" min="0" class="form-control text-end item-disc-val" data-idx="${idx}" value="${it.discount_value}" />
              <select class="form-select item-disc-type" data-idx="${idx}" style="max-width:56px;">
                <option value="flat" ${it.discount_type === "flat" ? "selected" : ""}>₹</option>
                <option value="percent" ${it.discount_type === "percent" ? "selected" : ""}>%</option>
              </select>
            </div>
          </td>
          <td style="width:82px;">
            <input type="number" step="0.01" min="0" max="100" class="form-control form-control-sm text-end item-gst" data-idx="${idx}" value="${it.gst_rate}" />
          </td>
          <td class="text-end fw-semibold small">${window.SmartBill.formatINR(line.lineTotal)}</td>
          <td class="text-end">
            <button type="button" class="btn btn-sm btn-outline-danger remove-item-btn" data-idx="${idx}"><i class="bi bi-x-lg"></i></button>
          </td>`;
        tbody.appendChild(tr);
      });
    }

    updateCartSummary(summary);
  }

  function updateBalancePreview(grandTotal) {
    const paid = Number(document.getElementById("paidAmountInput").value || 0);
    const bal = Math.max(0, round2(grandTotal - paid));
    document.getElementById("sumBalanceDue").textContent = window.SmartBill.formatINR(bal);
  }

  function renderProductGrid(products) {
    const grid = document.getElementById("posProductGrid");
    grid.innerHTML = "";
    if (!products.length) {
      grid.innerHTML = `<div class="col-12 text-center text-muted small py-3">No matching products found.</div>`;
      return;
    }
    products.forEach((p) => {
      const col = document.createElement("div");
      col.className = "col-sm-6 col-xl-4";
      col.innerHTML = `
        <div class="sb-pos-product h-100 d-flex flex-column justify-content-between">
          <div>
            <div class="fw-semibold small text-truncate" title="${escapeHtml(p.name)}">${escapeHtml(p.name)}</div>
              <div class="text-muted" style="font-size:0.72rem;">${escapeHtml(p.sku)} · GST ${p.gst_rate}%</div>
          </div>
          <div class="d-flex justify-content-between align-items-center mt-2">
            <span class="fw-bold text-primary small">${window.SmartBill.formatINR(p.selling_price)}</span>
            <span class="badge ${p.stock_qty <= 0 ? "badge-soft-danger" : "badge-soft-success"}" style="font-size:0.68rem;">
              ${p.stock_qty} ${p.unit}
            </span>
          </div>
        </div>`;
      col.querySelector(".sb-pos-product").addEventListener("click", () => addProductToCart(p));
      grid.appendChild(col);
    });
  }

  async function searchProducts(query) {
    const res = await fetch(`${cfg.searchProductsUrl}?q=${encodeURIComponent(query)}`);
    const data = await res.json();
    renderProductGrid(data.products || []);
  }

  async function scanBarcode(barcode) {
    const cleanBarcode = String(barcode || "").trim();
    const barcodeInput = document.getElementById("posBarcodeInput");
    if (!cleanBarcode) return;

    try {
      const res = await fetch(`${cfg.barcodeLookupUrl}?barcode=${encodeURIComponent(cleanBarcode)}`);
      const data = await res.json();
      if (!res.ok) {
        window.SmartBill.toast(data.error || "Product Not Found", "danger");
        return;
      }

      if (addProductToCart(data.product)) {
        window.SmartBill.toast(data.product.name + " added to bill", "success");
      }
    } catch (err) {
      window.SmartBill.toast("Could not scan barcode. Please try again.", "danger");
    } finally {
      if (barcodeInput) {
        barcodeInput.value = "";
        barcodeInput.focus();
      }
    }
  }

  async function saveInvoice(actionMode) {
    const customerId = document.getElementById("customerSelect").value;
    if (!customerId) {
      window.SmartBill.toast("Please select or add a customer.", "warning");
      return;
    }
    if (cart.length === 0) {
      window.SmartBill.toast("Please add at least one product to the bill.", "warning");
      return;
    }

    const payload = {
      draft_id: cfg.draftId || null,
      action: actionMode,
      customer_id: Number(customerId),
      invoice_date: document.getElementById("invoiceDateInput").value,
      template_name: document.getElementById("templateSelect").value,
      supply_type: document.getElementById("supplyTypeSelect").value,
      bill_discount_type: document.getElementById("billDiscountType").value,
      bill_discount_value: Number(document.getElementById("billDiscountValue").value || 0),
      payment_method: document.getElementById("paymentMethodSelect").value,
      paid_amount: Number(document.getElementById("paidAmountInput").value || 0),
      payment_reference: document.getElementById("paymentRefInput").value,
      payment_notes: document.getElementById("paymentNotesInput").value,
      invoice_notes: document.getElementById("invoiceNotesInput").value,
      coupon_code: appliedCoupon ? appliedCoupon.coupon_code : "",
      items: cart,
    };

    window.SmartBill.showLoading();
    try {
      const res = await fetch(cfg.saveInvoiceUrl, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": window.SmartBill.getCsrfToken(),
        },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok) {
        window.SmartBill.toast(data.error || "Could not save invoice.", "danger");
        return;
      }
      window.SmartBill.toast(data.message, "success");
      window.location.href = data.redirect_url;
    } catch (err) {
      window.SmartBill.toast("Network error while saving invoice.", "danger");
    } finally {
      window.SmartBill.hideLoading();
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    renderProductGrid(cfg.initialProducts || []);
    if (cfg.initialCart && cfg.initialCart.length) {
      cart = cfg.initialCart;
    }
    renderCart();

    const barcodeInput = document.getElementById("posBarcodeInput");
    let barcodeTimer = null;
    barcodeInput.focus();
    barcodeInput.addEventListener("keydown", function (e) {
      if (e.key === "Enter") {
        e.preventDefault();
        clearTimeout(barcodeTimer);
        scanBarcode(barcodeInput.value);
      }
    });
    barcodeInput.addEventListener("input", function () {
      clearTimeout(barcodeTimer);
      const barcode = barcodeInput.value.trim();
      if (barcode.length >= 6) {
        barcodeTimer = setTimeout(() => scanBarcode(barcode), 120);
      }
    });

    // Product search debounce + Enter quick-add
    let timer = null;
    const searchInput = document.getElementById("posProductSearch");
    searchInput.addEventListener("input", function () {
      clearTimeout(timer);
      timer = setTimeout(() => searchProducts(searchInput.value), 200);
    });
    searchInput.addEventListener("keydown", async function (e) {
      if (e.key === "Enter") {
        e.preventDefault();
        const res = await fetch(`${cfg.searchProductsUrl}?q=${encodeURIComponent(searchInput.value)}`);
        const data = await res.json();
        const list = data.products || [];
        renderProductGrid(list);
        if (list.length === 1) {
          addProductToCart(list[0]);
          searchInput.value = "";
        }
      }
    });

    document.getElementById("addCustomItemBtn").addEventListener("click", addCustomItem);

    async function applyCoupon() {
      const customerId = document.getElementById("customerSelect").value;
      const code = document.getElementById("couponCodeInput").value.trim().toUpperCase();
      if (!customerId) {
        window.SmartBill.toast("Please select a customer before applying a coupon.", "warning");
        return;
      }
      if (!code) {
        window.SmartBill.toast("Enter a coupon code.", "warning");
        return;
      }
      if (!cart.length) {
        window.SmartBill.toast("Add at least one item before applying a coupon.", "warning");
        return;
      }
      try {
        const res = await fetch(cfg.validateCouponUrl, {
          method: "POST",
          headers: {"Content-Type": "application/json", "X-CSRFToken": window.SmartBill.getCsrfToken()},
          body: JSON.stringify({coupon_code: code, customer_id: Number(customerId), items: cart})
        });
        const data = await res.json();
        if (!res.ok) {
          window.SmartBill.toast(data.error || "Coupon could not be applied.", "danger");
          return;
        }
        appliedCoupon = data;
        document.getElementById("couponCodeInput").value = data.coupon_code;
        document.getElementById("couponAppliedBox").classList.remove("d-none");
        document.getElementById("couponNameText").textContent = data.offer_name;
        document.getElementById("couponCodeText").textContent = "(" + data.coupon_code + ")";
        document.getElementById("couponDiscountText").textContent = "Discount: " + window.SmartBill.formatINR(data.discount);
        window.SmartBill.toast(data.offer_name + " applied", "success");
      } catch (err) {
        window.SmartBill.toast("Could not validate coupon.", "danger");
      }
    }

    document.getElementById("applyCouponBtn").addEventListener("click", applyCoupon);
    document.getElementById("couponCodeInput").addEventListener("keydown", function (e) {
      if (e.key === "Enter") { e.preventDefault(); applyCoupon(); }
    });
    document.getElementById("removeCouponBtn").addEventListener("click", function () {
      appliedCoupon = null;
      document.getElementById("couponCodeInput").value = "";
      document.getElementById("couponAppliedBox").classList.add("d-none");
    });

    // Cart input delegation
    document.getElementById("cartItemsBody").addEventListener("input", function (e) {
      const idx = Number(e.target.dataset.idx);
      if (Number.isNaN(idx) || !cart[idx]) return;
      if (e.target.classList.contains("item-name")) cart[idx].product_name = e.target.value;
      if (e.target.classList.contains("item-qty")) cart[idx].quantity = Number(e.target.value || 0);
      if (e.target.classList.contains("item-price")) cart[idx].unit_price = Number(e.target.value || 0);
      if (e.target.classList.contains("item-disc-val")) cart[idx].discount_value = Number(e.target.value || 0);
      if (e.target.classList.contains("item-gst")) cart[idx].gst_rate = Number(e.target.value || 0);

      const summary = computeTotals();
      const lineTotalCell = e.target.closest("tr").querySelector("td:nth-last-child(2)");
      if (lineTotalCell && summary.preLines[idx]) {
        lineTotalCell.textContent = window.SmartBill.formatINR(summary.preLines[idx].lineTotal);
      }
      updateCartSummary(summary);
    });
    document.getElementById("cartItemsBody").addEventListener("change", function (e) {
      const idx = Number(e.target.dataset.idx);
      if (e.target.classList.contains("item-disc-type") && cart[idx]) {
        cart[idx].discount_type = e.target.value;
        const summary = computeTotals();
        const lineTotalCell = e.target.closest("tr").querySelector("td:nth-last-child(2)");
        if (lineTotalCell && summary.preLines[idx]) {
          lineTotalCell.textContent = window.SmartBill.formatINR(summary.preLines[idx].lineTotal);
        }
        updateCartSummary(summary);
      }
    });
    document.getElementById("cartItemsBody").addEventListener("click", function (e) {
      const btn = e.target.closest(".remove-item-btn");
      if (!btn) return;
      const idx = Number(btn.dataset.idx);
      cart.splice(idx, 1);
      renderCart();
    });

    // Discount, Supply type, Payment bindings
    ["supplyTypeSelect", "billDiscountType", "billDiscountValue"].forEach((id) => {
      document.getElementById(id).addEventListener("input", renderCart);
      document.getElementById(id).addEventListener("change", renderCart);
    });

    document.getElementById("paymentMethodSelect").addEventListener("change", function (e) {
      if (e.target.value === "credit") {
        document.getElementById("autoFullPay").checked = false;
        document.getElementById("paidAmountInput").value = "0.00";
      }
      renderCart();
    });
    document.getElementById("autoFullPay").addEventListener("change", renderCart);
    document.getElementById("paidAmountInput").addEventListener("input", function () {
      document.getElementById("autoFullPay").checked = false;
      updateBalancePreview(computeTotals().grandTotal);
    });

    // Auto-select IGST when customer state differs from shop state
    document.getElementById("customerSelect").addEventListener("change", function (e) {
      const opt = e.target.selectedOptions[0];
      if (!opt) return;
      const custState = opt.dataset.state || "";
      if (cfg.enableIgstAuto && custState && cfg.shopStateCode && custState !== cfg.shopStateCode) {
        document.getElementById("supplyTypeSelect").value = "inter_state";
      } else {
        document.getElementById("supplyTypeSelect").value = "intra_state";
      }
      renderCart();
    });

    // Save Draft / Finalize buttons
    document.getElementById("saveDraftBtn").addEventListener("click", () => saveInvoice("draft"));
    document.getElementById("finalizeInvoiceBtn").addEventListener("click", () => saveInvoice("finalize"));

    // Quick-Add Customer AJAX Modal
    document.getElementById("quickCustomerForm").addEventListener("submit", async function (e) {
      e.preventDefault();
      const formData = new FormData(e.target);
      const body = Object.fromEntries(formData.entries());
      try {
        const res = await fetch(cfg.quickCustomerUrl, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": window.SmartBill.getCsrfToken(),
          },
          body: JSON.stringify(body),
        });
        const data = await res.json();
        if (!res.ok) {
          window.SmartBill.toast(data.error || "Failed to add customer.", "danger");
          return;
        }
        const c = data.customer;
        const select = document.getElementById("customerSelect");
        const opt = document.createElement("option");
        opt.value = c.id;
        opt.dataset.state = c.state_code || "";
        opt.textContent = `${c.name} (${c.phone})`;
        select.appendChild(opt);
        select.value = c.id;
        select.dispatchEvent(new Event("change"));
        bootstrap.Modal.getInstance(document.getElementById("quickCustomerModal")).hide();
        e.target.reset();
        window.SmartBill.toast(`Customer '${c.name}' added and selected.`, "success");
      } catch (err) {
        window.SmartBill.toast("Failed to create customer.", "danger");
      }
    });
  });
})();
