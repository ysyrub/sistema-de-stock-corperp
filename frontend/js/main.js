const state = {
  apiBase: resolveApiBase(),
  products: [],
  cart: [],
  lastSale: null,
  lastDispatch: null,
};

const dom = {
  serverDot: document.getElementById("serverDot"),
  serverStatus: document.getElementById("serverStatus"),
  apiBaseInput: document.getElementById("apiBaseInput"),
  saveApiBase: document.getElementById("saveApiBase"),
  tabs: document.querySelectorAll(".tab-button"),
  modules: document.querySelectorAll(".module"),
  barcodeInput: document.getElementById("barcodeInput"),
  scanButton: document.getElementById("scanButton"),
  quickProducts: document.getElementById("quickProducts"),
  cartBody: document.getElementById("cartBody"),
  customerName: document.getElementById("customerName"),
  customerDocument: document.getElementById("customerDocument"),
  paymentMethod: document.getElementById("paymentMethod"),
  subtotalValue: document.getElementById("subtotalValue"),
  taxValue: document.getElementById("taxValue"),
  costValue: document.getElementById("costValue"),
  totalValue: document.getElementById("totalValue"),
  completeSale: document.getElementById("completeSale"),
  printButton: document.getElementById("printButton"),
  printFormat: document.getElementById("printFormat"),
  saleNotice: document.getElementById("saleNotice"),
  dispatchInput: document.getElementById("dispatchInput"),
  dispatchButton: document.getElementById("dispatchButton"),
  dispatchResult: document.getElementById("dispatchResult"),
  dispatchFacts: document.getElementById("dispatchFacts"),
  productGrid: document.getElementById("productGrid"),
  refreshProducts: document.getElementById("refreshProducts"),
  printSurface: document.getElementById("printSurface"),
};

function resolveApiBase() {
  const saved = localStorage.getItem("corperpApiBase");
  if (saved) return saved.replace(/\/$/, "");
  if (window.CORPERP_API_BASE) return String(window.CORPERP_API_BASE).replace(/\/$/, "");
  if (location.hostname.endsWith("vercel.app")) return "https://sistema-de-stock-corperp-api.onrender.com";
  if (location.protocol === "file:") return "http://127.0.0.1:5000";
  return "";
}

function formatMoney(value) {
  return Number(value || 0).toFixed(4);
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

async function api(path, options = {}) {
  const response = await fetch(`${state.apiBase}${path}`, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.error || data.detail || `Error HTTP ${response.status}`);
  }
  return data;
}

async function checkServer() {
  try {
    const health = await api("/api/health");
    dom.serverDot.className = "status-dot online";
    dom.serverStatus.textContent = `API lista (${health.engine})`;
  } catch (error) {
    dom.serverDot.className = "status-dot offline";
    dom.serverStatus.textContent = "API sin conexion";
  }
}

async function loadProducts() {
  try {
    const data = await api("/api/productos");
    state.products = data.products || [];
    renderQuickProducts();
    renderProductGrid();
  } catch (error) {
    showNotice(`No se pudieron cargar productos: ${error.message}`, "danger");
  }
}

function renderQuickProducts() {
  dom.quickProducts.innerHTML = state.products
    .map((product) => `<button type="button" data-barcode="${escapeHtml(product.barcode_number)}">${escapeHtml(product.barcode_number)} · ${escapeHtml(product.product_name)}</button>`)
    .join("");
}

function renderProductGrid() {
  dom.productGrid.innerHTML = state.products
    .map(
      (product) => `
        <article class="product-card">
          <h3>${escapeHtml(product.product_name)}</h3>
          <p><strong>Barcode:</strong> ${escapeHtml(product.barcode_number)}</p>
          <p><strong>Precio:</strong> ${formatMoney(product.standard_price)}</p>
          <p><strong>Costo:</strong> ${formatMoney(product.average_cost)}</p>
          <p><strong>Stock:</strong> ${formatMoney(product.current_stock)} ${escapeHtml(product.unit)}</p>
        </article>
      `,
    )
    .join("");
}

async function scanBarcode(barcodeValue) {
  const barcode = String(barcodeValue || dom.barcodeInput.value).trim();
  if (!barcode) return;
  try {
    const data = await api(`/api/producto/${encodeURIComponent(barcode)}`);
    addProductToCart(data.product);
    dom.barcodeInput.value = "";
    dom.barcodeInput.focus();
    showNotice(`${data.product.product_name} agregado al carrito.`, "success");
  } catch (error) {
    showNotice(error.message, "danger");
  }
}

function addProductToCart(product) {
  const existing = state.cart.find((item) => item.barcode_number === product.barcode_number);
  if (existing) {
    existing.quantity += 1;
  } else {
    state.cart.push({ ...product, quantity: 1 });
  }
  renderCart();
}

function removeCartItem(barcode) {
  state.cart = state.cart.filter((item) => item.barcode_number !== barcode);
  renderCart();
}

function calculateCartTotals() {
  return state.cart.reduce(
    (totals, item) => {
      const quantity = Number(item.quantity);
      const price = Number(item.standard_price);
      const cost = Number(item.average_cost);
      const taxRate = Number(item.tax_rate);
      const subtotal = price * quantity;
      const tax = subtotal * taxRate;
      totals.subtotal += subtotal;
      totals.tax += tax;
      totals.total += subtotal + tax;
      totals.cost += cost * quantity;
      return totals;
    },
    { subtotal: 0, tax: 0, total: 0, cost: 0 },
  );
}

function renderCart() {
  if (!state.cart.length) {
    dom.cartBody.innerHTML = '<tr class="empty-row"><td colspan="6">El carrito esta listo para recibir escaneos.</td></tr>';
  } else {
    dom.cartBody.innerHTML = state.cart
      .map((item) => {
        const quantity = Number(item.quantity);
        const subtotal = Number(item.standard_price) * quantity;
        const tax = subtotal * Number(item.tax_rate);
        const total = subtotal + tax;
        return `
          <tr>
            <td>
              <strong>${escapeHtml(item.product_name)}</strong><br>
              <small>${escapeHtml(item.barcode_number)} · ${escapeHtml(item.sku)}</small>
            </td>
            <td>${formatMoney(quantity)}</td>
            <td>${formatMoney(item.standard_price)}</td>
            <td>${formatMoney(tax)}</td>
            <td>${formatMoney(total)}</td>
            <td><button class="remove-item" type="button" data-remove="${escapeHtml(item.barcode_number)}">x</button></td>
          </tr>
        `;
      })
      .join("");
  }
  const totals = calculateCartTotals();
  dom.subtotalValue.textContent = formatMoney(totals.subtotal);
  dom.taxValue.textContent = formatMoney(totals.tax);
  dom.totalValue.textContent = formatMoney(totals.total);
  dom.costValue.textContent = formatMoney(totals.cost);
}

function showNotice(message, type = "") {
  dom.saleNotice.className = `notice ${type}`.trim();
  dom.saleNotice.textContent = message;
}

async function completeSale() {
  if (!state.cart.length) {
    showNotice("Agrega al menos un producto antes de procesar.", "danger");
    return;
  }
  try {
    const payload = {
      customer_name: dom.customerName.value,
      customer_document: dom.customerDocument.value,
      payment_method: dom.paymentMethod.value,
      items: state.cart.map((item) => ({ barcode_number: item.barcode_number, quantity: item.quantity })),
    };
    const data = await api("/api/ventas", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    state.lastSale = data;
    state.cart = [];
    renderCart();
    await loadProducts();
    showNotice(`Venta ${data.sale.sale_number} procesada. Retiro: ${data.pickup.codigo_retiro}.`, "success");
    renderPrintDocument(dom.printFormat.value);
  } catch (error) {
    showNotice(error.message, "danger");
  }
}

function saleForPrinting() {
  if (state.lastSale) return state.lastSale;
  const totals = calculateCartTotals();
  return {
    sale: {
      sale_number: "PREVENTA",
      customer_name: dom.customerName.value || "Cliente mostrador",
      customer_document: dom.customerDocument.value || "SIN-DOCUMENTO",
      payment_method: dom.paymentMethod.value,
      payment_status: dom.paymentMethod.value === "CREDITO" ? "PENDIENTE" : "PAGADO",
      subtotal: formatMoney(totals.subtotal),
      tax_total: formatMoney(totals.tax),
      grand_total: formatMoney(totals.total),
      items: state.cart.map((item) => {
        const quantity = Number(item.quantity);
        const subtotal = Number(item.standard_price) * quantity;
        const tax = subtotal * Number(item.tax_rate);
        return {
          product_name: item.product_name,
          barcode_number: item.barcode_number,
          quantity: formatMoney(quantity),
          frozen_sale_price: formatMoney(item.standard_price),
          line_tax: formatMoney(tax),
          line_total: formatMoney(subtotal + tax),
        };
      }),
    },
    pickup: {
      codigo_retiro: "SE-GENERA-AL-PROCESAR",
      estado_autorizacion: "PREVENTA",
      estado_entrega: "EN_ALMACEN",
    },
  };
}

function renderPrintDocument(format, forcedData = null) {
  const data = forcedData || saleForPrinting();
  if (format === "dispatch") {
    dom.printSurface.innerHTML = dispatchTemplate(data);
    return;
  }
  if (format === "pickup") {
    dom.printSurface.innerHTML = pickupTemplate(data);
    return;
  }
  dom.printSurface.innerHTML = saleTemplate(data, format);
}

function saleTemplate(data, format) {
  const sale = data.sale;
  const items = sale.items || [];
  const title = format === "ticket" ? "Ticket POS" : "Factura Corporativa";
  return `
    <article class="print-page">
      <div class="print-logo">(ACA VA EL LOGO)</div>
      <h1>${title}</h1>
      <div class="print-meta">
        <span><strong>Venta:</strong> ${escapeHtml(sale.sale_number)}</span>
        <span><strong>Fecha:</strong> ${new Date().toLocaleString()}</span>
        <span><strong>Cliente:</strong> ${escapeHtml(sale.customer_name)}</span>
        <span><strong>Documento:</strong> ${escapeHtml(sale.customer_document)}</span>
        <span><strong>Pago:</strong> ${escapeHtml(sale.payment_method)} / ${escapeHtml(sale.payment_status)}</span>
        <span><strong>Retiro:</strong> ${escapeHtml(data.pickup.codigo_retiro)}</span>
      </div>
      <table class="print-table">
        <thead>
          <tr>
            <th>Item</th>
            <th class="num">Cant.</th>
            <th class="num">Precio</th>
            <th class="num">IVA</th>
            <th class="num">Total</th>
          </tr>
        </thead>
        <tbody>
          ${items
            .map(
              (item) => `
                <tr>
                  <td>${escapeHtml(item.product_name || item.product_name_snapshot)}<br><small>${escapeHtml(item.barcode_number || item.barcode_snapshot)}</small></td>
                  <td class="num">${formatMoney(item.quantity)}</td>
                  <td class="num">${formatMoney(item.frozen_sale_price)}</td>
                  <td class="num">${formatMoney(item.line_tax)}</td>
                  <td class="num">${formatMoney(item.line_total)}</td>
                </tr>
              `,
            )
            .join("")}
        </tbody>
      </table>
      <div class="print-totals">
        <div><span>Subtotal</span><strong>${formatMoney(sale.subtotal)}</strong></div>
        <div><span>IVA</span><strong>${formatMoney(sale.tax_total)}</strong></div>
        <div><span>Total</span><strong>${formatMoney(sale.grand_total)}</strong></div>
      </div>
      <p class="legal-copy">Documento operativo emitido por Sistema de Stock CorpERP. Precios congelados para auditoria historica.</p>
    </article>
  `;
}

function pickupTemplate(data) {
  const sale = data.sale;
  return `
    <article class="print-page">
      <div class="print-logo">(ACA VA EL LOGO)</div>
      <h1>Ticket de Retiro</h1>
      <div class="print-meta">
        <span><strong>Codigo:</strong> ${escapeHtml(data.pickup.codigo_retiro)}</span>
        <span><strong>Venta:</strong> ${escapeHtml(sale.sale_number)}</span>
        <span><strong>Cliente:</strong> ${escapeHtml(sale.customer_name)}</span>
        <span><strong>Estado:</strong> ${escapeHtml(data.pickup.estado_autorizacion)}</span>
        <span><strong>Total:</strong> ${formatMoney(sale.grand_total)}</span>
      </div>
      <p>Presentar este comprobante en almacen para retirar mercaderia.</p>
      <p>El retiro solo procede si el sistema muestra AUTORIZADO_PAGADO.</p>
      <div class="signature-boxes">
        <div class="signature-line">Firma cliente</div>
        <div class="signature-line">Firma almacen</div>
      </div>
    </article>
  `;
}

function dispatchTemplate(dispatch) {
  return `
    <article class="print-page">
      <div class="print-logo">(ACA VA EL LOGO)</div>
      <h1>Ticket de Despacho Empresarial</h1>
      <div class="print-meta">
        <span><strong>Retiro:</strong> ${escapeHtml(dispatch.codigo_retiro)}</span>
        <span><strong>Venta:</strong> ${escapeHtml(dispatch.sale_number)}</span>
        <span><strong>Cliente:</strong> ${escapeHtml(dispatch.customer_name)}</span>
        <span><strong>Documento:</strong> ${escapeHtml(dispatch.customer_document)}</span>
        <span><strong>Autorizacion:</strong> ${escapeHtml(dispatch.estado_autorizacion)}</span>
        <span><strong>Entrega:</strong> ${escapeHtml(dispatch.estado_entrega)}</span>
        <span><strong>Salida:</strong> ${escapeHtml(dispatch.fecha_despacho || new Date().toLocaleString())}</span>
        <span><strong>Lote:</strong> ${escapeHtml(dispatch.salida_lote || "LOTE-AUTO")}</span>
      </div>
      <p>Mercaderia entregada al cliente previa validacion de pago y retiro.</p>
      <div class="signature-boxes">
        <div class="signature-line">Conformidad cliente</div>
        <div class="signature-line">Responsable almacen</div>
        <div class="signature-line">Control auditoria</div>
      </div>
    </article>
  `;
}

function printCurrent(format) {
  const printClass = `print-${format}`;
  renderPrintDocument(format);
  document.body.classList.remove("print-invoice", "print-ticket", "print-pickup", "print-dispatch");
  document.body.classList.add(printClass);
  window.print();
  window.setTimeout(() => document.body.classList.remove(printClass), 500);
}

async function verifyDispatch() {
  const token = dom.dispatchInput.value.trim();
  if (!token) return;
  try {
    const verification = await api(`/api/logistica/verificar/${encodeURIComponent(token)}`);
    if (!verification.authorized) {
      state.lastDispatch = verification.dispatch;
      renderDispatchFacts(verification.dispatch);
      dom.dispatchResult.className = "warehouse-result danger";
      dom.dispatchResult.textContent = "RETENIDO: paquete pendiente de pago.";
      return;
    }
    const delivered = await api("/api/logistica/despachar", {
      method: "POST",
      body: JSON.stringify({ token }),
    });
    state.lastDispatch = delivered.dispatch;
    renderDispatchFacts(delivered.dispatch);
    dom.dispatchResult.className = "warehouse-result success";
    dom.dispatchResult.textContent = "AUTORIZADO Y ENTREGADO: imprimiendo ticket de despacho.";
    dom.printSurface.innerHTML = dispatchTemplate(delivered.dispatch);
    document.body.classList.remove("print-invoice", "print-ticket", "print-pickup", "print-dispatch");
    document.body.classList.add("print-dispatch");
    window.print();
    window.setTimeout(() => document.body.classList.remove("print-dispatch"), 500);
  } catch (error) {
    dom.dispatchResult.className = "warehouse-result danger";
    dom.dispatchResult.textContent = error.message;
  }
}

function renderDispatchFacts(dispatch) {
  if (!dispatch) {
    dom.dispatchFacts.innerHTML = "<p>No hay despacho activo.</p>";
    return;
  }
  dom.dispatchFacts.innerHTML = `
    <div class="fact-row"><span>Codigo retiro</span><strong>${escapeHtml(dispatch.codigo_retiro)}</strong></div>
    <div class="fact-row"><span>Venta</span><strong>${escapeHtml(dispatch.sale_number)}</strong></div>
    <div class="fact-row"><span>Cliente</span><strong>${escapeHtml(dispatch.customer_name)}</strong></div>
    <div class="fact-row"><span>Autorizacion</span><strong>${escapeHtml(dispatch.estado_autorizacion)}</strong></div>
    <div class="fact-row"><span>Entrega</span><strong>${escapeHtml(dispatch.estado_entrega)}</strong></div>
    <div class="fact-row"><span>Total</span><strong>${formatMoney(dispatch.grand_total)}</strong></div>
  `;
}

function switchModule(moduleName) {
  dom.tabs.forEach((tab) => tab.classList.toggle("active", tab.dataset.module === moduleName));
  dom.modules.forEach((module) => module.classList.toggle("active", module.id === `module-${moduleName}`));
  if (moduleName === "pos") dom.barcodeInput.focus();
  if (moduleName === "logistica") dom.dispatchInput.focus();
}

function bindEvents() {
  dom.apiBaseInput.value = state.apiBase || location.origin;
  dom.saveApiBase.addEventListener("click", async () => {
    state.apiBase = dom.apiBaseInput.value.trim().replace(/\/$/, "");
    localStorage.setItem("corperpApiBase", state.apiBase);
    await checkServer();
    await loadProducts();
  });
  dom.tabs.forEach((tab) => tab.addEventListener("click", () => switchModule(tab.dataset.module)));
  dom.scanButton.addEventListener("click", () => scanBarcode());
  dom.barcodeInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter") scanBarcode();
  });
  dom.quickProducts.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-barcode]");
    if (button) scanBarcode(button.dataset.barcode);
  });
  dom.cartBody.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-remove]");
    if (button) removeCartItem(button.dataset.remove);
  });
  dom.completeSale.addEventListener("click", completeSale);
  dom.printButton.addEventListener("click", () => printCurrent(dom.printFormat.value));
  dom.dispatchButton.addEventListener("click", verifyDispatch);
  dom.dispatchInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter") verifyDispatch();
  });
  dom.refreshProducts.addEventListener("click", loadProducts);
}

async function init() {
  bindEvents();
  renderCart();
  renderDispatchFacts(null);
  await checkServer();
  await loadProducts();
  dom.barcodeInput.focus();
}

init();
