// Ajrak House storefront. Product images are drawn as block-print SVG from each product's dyes.
const $ = (s) => document.querySelector(s);
const HEX = /^#[0-9a-fA-F]{6}$/;
const money = (n) => "Rs " + n.toLocaleString("en-PK");
let products = new Map();
let uid = 0;

// ---------- block-print drawing ----------
function tile(motif, [ground, print, accent]) {
  if (motif === "trellis") return `
    <rect width="40" height="40" fill="${ground}"/>
    <path d="M20 3 L37 20 L20 37 L3 20Z" fill="none" stroke="${print}" stroke-width="3"/>
    <circle cx="20" cy="20" r="4.5" fill="${accent}"/>
    <circle cx="0" cy="0" r="4" fill="${print}"/><circle cx="40" cy="0" r="4" fill="${print}"/>
    <circle cx="0" cy="40" r="4" fill="${print}"/><circle cx="40" cy="40" r="4" fill="${print}"/>`;
  if (motif === "dots") return `
    <rect width="40" height="40" fill="${ground}"/>
    <circle cx="20" cy="20" r="9" fill="${print}"/><circle cx="20" cy="20" r="3.5" fill="${accent}"/>
    <circle cx="0" cy="0" r="5" fill="${print}"/><circle cx="40" cy="0" r="5" fill="${print}"/>
    <circle cx="0" cy="40" r="5" fill="${print}"/><circle cx="40" cy="40" r="5" fill="${print}"/>`;
  // rosette: the eight-pointed star at the heart of most ajrak blocks
  return `
    <rect width="40" height="40" fill="${ground}"/>
    <rect x="10" y="10" width="20" height="20" fill="${print}"/>
    <rect x="10" y="10" width="20" height="20" fill="${print}" transform="rotate(45 20 20)"/>
    <circle cx="20" cy="20" r="5" fill="${accent}"/>
    <circle cx="20" cy="20" r="2" fill="${ground}"/>
    <circle cx="0" cy="0" r="2.5" fill="${accent}"/><circle cx="40" cy="0" r="2.5" fill="${accent}"/>
    <circle cx="0" cy="40" r="2.5" fill="${accent}"/><circle cx="40" cy="40" r="2.5" fill="${accent}"/>`;
}

function border([ground, print, accent]) {
  return `<rect width="16" height="22" fill="${ground}"/>
    <rect y="0" width="16" height="3" fill="${accent}"/>
    <polygon points="0,19 8,6 16,19" fill="${print}"/>
    <rect y="19" width="16" height="3" fill="${accent}"/>`;
}

function cloth(motif, colours, w = 200, h = 250, scale = 1) {
  const c = colours.every((x) => HEX.test(x)) ? colours : ["#1F2A5C", "#9E2B1E", "#FFFFFF"];
  const id = "p" + ++uid;
  const s = 40 * scale, b = 22 * scale;
  return `<svg viewBox="0 0 ${w} ${h}" preserveAspectRatio="xMidYMid slice" aria-hidden="true" xmlns="http://www.w3.org/2000/svg">
    <defs>
      <pattern id="${id}f" width="${s}" height="${s}" patternUnits="userSpaceOnUse">
        <g transform="scale(${scale})">${tile(motif, c)}</g></pattern>
      <pattern id="${id}b" width="${16 * scale}" height="${b}" patternUnits="userSpaceOnUse">
        <g transform="scale(${scale})">${border(c)}</g></pattern>
    </defs>
    <rect width="${w}" height="${h}" fill="url(#${id}f)"/>
    <rect width="${w}" height="${b}" fill="url(#${id}b)"/>
    <rect y="${h - b}" width="${w}" height="${b}" fill="url(#${id}b)" transform="rotate(180 ${w / 2} ${h - b / 2})"/>
  </svg>`;
}

function heroCloth() {
  // Three printed panels side by side, like a shawl folded on a workshop table.
  const W = 500, H = 400, third = W / 3;
  const panels = [["rosette", ["#1F2A5C", "#9E2B1E", "#FFFFFF"]],
                  ["trellis", ["#9E2B1E", "#000000", "#FFFFFF"]],
                  ["rosette", ["#000000", "#FFFFFF", "#9E2B1E"]]];
  const inner = panels.map(([m, c], i) =>
    `<svg x="${i * third}" width="${third}" height="${H}" viewBox="0 0 ${third} ${H}" preserveAspectRatio="xMidYMid slice">
      ${cloth(m, c, third, H, 1.4).replace(/^<svg[^>]*>|<\/svg>\s*$/g, "")}</svg>`).join("");
  $("#hero-cloth").innerHTML = `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid slice" aria-hidden="true">${inner}
    <rect x="${third - 1.5}" width="3" height="${H}" fill="#FFFFFF"/><rect x="${2 * third - 1.5}" width="3" height="${H}" fill="#FFFFFF"/></svg>`;
}

// ---------- bag ----------
const bag = {
  read() { try { return JSON.parse(localStorage.getItem("ajrak-bag")) || {}; } catch { return {}; } },
  write(b) { try { localStorage.setItem("ajrak-bag", JSON.stringify(b)); } catch {} render(); },
  set(pid, qty) {
    const b = this.read();
    const max = products.get(pid)?.stock ?? 0;
    qty = Math.min(qty, max);
    if (qty > 0) b[pid] = qty; else delete b[pid];
    this.write(b);
  },
};

function render() {
  const b = bag.read();
  const lines = Object.entries(b).filter(([pid]) => products.has(+pid));
  const count = lines.reduce((n, [, q]) => n + q, 0);
  $("#bag-count").textContent = count;
  $("#open-bag").setAttribute("aria-label", `Bag, ${count} item${count === 1 ? "" : "s"}`);

  const list = $("#bag-lines");
  list.replaceChildren(...lines.map(([pid, q]) => {
    const p = products.get(+pid);
    const li = document.createElement("li");
    li.className = "line";
    li.innerHTML = `<div class="mini">${cloth(p.motif, p.colours, 60, 60, .7)}</div>
      <div><div class="name"></div><div class="sub"></div></div>
      <div class="qty"><button type="button" data-d="-1"></button><span></span><button type="button" data-d="1"></button></div>`;
    li.querySelector(".name").textContent = p.name;
    li.querySelector(".sub").textContent = money(p.price * q);
    li.querySelector(".qty span").textContent = q;
    const [minus, plus] = li.querySelectorAll(".qty button");
    minus.textContent = "−"; minus.setAttribute("aria-label", `One fewer ${p.name}`);
    plus.textContent = "+"; plus.setAttribute("aria-label", `One more ${p.name}`);
    plus.disabled = q >= p.stock;
    minus.onclick = () => bag.set(p.id, q - 1);
    plus.onclick = () => bag.set(p.id, q + 1);
    return li;
  }));
  const total = lines.reduce((n, [pid, q]) => n + products.get(+pid).price * q, 0);
  $("#bag-total").textContent = money(total);
  $("#bag-empty").hidden = lines.length > 0 || !$("#placed").hidden;
  $("#checkout").hidden = lines.length === 0;
}

// ---------- catalog ----------
async function loadCatalog() {
  const status = $("#catalog-status");
  try {
    const r = await fetch("/api/products");
    if (!r.ok) throw new Error();
    const data = await r.json();
    products = new Map(data.map((p) => [p.id, p]));
    status.textContent = "";
    $("#grid").replaceChildren(...data.map(card));
    render();
  } catch {
    status.textContent = "The catalog didn't load. Check that the catalog service is running, then reload the page.";
  }
}

function card(p) {
  const li = document.createElement("li");
  li.className = "piece";
  li.dataset.productId = p.id;
  li.innerHTML = `<div class="swatch" role="img"></div><h3></h3><p class="desc"></p>
    <div class="meta"><span class="price"></span><span class="stock"></span></div>
    <button type="button" class="button add"></button>`;
  const sw = li.querySelector(".swatch");
  sw.innerHTML = cloth(p.motif, p.colours);
  sw.setAttribute("aria-label", `${p.name}, ${p.motif} print`);
  li.querySelector("h3").textContent = p.name;
  li.querySelector(".desc").textContent = p.description;
  li.querySelector(".price").textContent = money(p.price);
  const stock = li.querySelector(".stock");
  stock.textContent = p.stock === 0 ? "Sold out" : `${p.stock} left`;
  stock.classList.toggle("low", p.stock > 0 && p.stock <= 10);
  const add = li.querySelector(".add");
  add.textContent = p.stock === 0 ? "Sold out" : "Add to bag";
  add.disabled = p.stock === 0;
  li.querySelector("h3").id = `name-${p.id}`;
  add.setAttribute("aria-describedby", `name-${p.id}`);
  add.onclick = () => {
    bag.set(p.id, (bag.read()[p.id] || 0) + 1);
    const c = $("#bag-count");
    c.classList.remove("bump"); void c.offsetWidth; c.classList.add("bump");
    add.textContent = "Added";
    setTimeout(() => (add.textContent = "Add to bag"), 1200);
  };
  return li;
}

// ---------- checkout ----------
$("#checkout").addEventListener("submit", async (e) => {
  e.preventDefault();
  const err = $("#checkout-error"), btn = $("#place-order");
  err.textContent = "";
  const form = new FormData(e.target);
  const items = Object.entries(bag.read()).map(([pid, q]) => ({ product_id: +pid, quantity: q }));
  btn.disabled = true; btn.textContent = "Placing order…";
  try {
    const r = await fetch("/api/orders", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ customer: form.get("customer"), email: form.get("email"), items }),
    });
    const body = await r.json().catch(() => ({}));
    if (!r.ok) {
      const p = products.get(body.product_id);
      err.textContent = r.status === 409 && p
        ? `${p.name} has fewer pieces left than you asked for. Lower the quantity and place the order again.`
        : body.error || "The order didn't go through. Try again in a moment.";
      await loadCatalog();
      return;
    }
    try { localStorage.setItem("ajrak-email", body.email); } catch {}
    bag.write({});
    $("#placed").hidden = false;
    const units = body.items.reduce((n, i) => n + i.quantity, 0);
    $("#placed-title").textContent = `Order ${body.id} placed`;
    $("#placed-text").textContent = `${money(body.total)} for ${units} piece${units === 1 ? "" : "s"}. ` +
      `We'll email ${body.email} when it leaves the workshop.`;
    e.target.reset();
    await loadCatalog();
  } catch {
    err.textContent = "The order didn't go through. Check your connection and try again.";
  } finally {
    btn.disabled = false; btn.textContent = "Place order";
  }
});

// ---------- orders ----------
async function loadOrders(email) {
  const status = $("#orders-status"), list = $("#orders-list");
  status.textContent = "Looking up orders…";
  list.replaceChildren();
  try {
    const r = await fetch("/api/orders?email=" + encodeURIComponent(email));
    if (!r.ok) throw new Error();
    const orders = await r.json();
    status.textContent = orders.length ? "" : `No orders for ${email} yet. Orders appear here as soon as they're placed.`;
    list.replaceChildren(...orders.map((o) => {
      const li = document.createElement("li");
      li.className = "order";
      li.innerHTML = `<div class="order-head"><h3></h3><strong></strong></div><p class="when"></p><ul></ul>`;
      li.querySelector("h3").textContent = `Order ${o.id}`;
      li.querySelector("strong").textContent = money(o.total);
      li.querySelector(".when").textContent = `Placed ${new Date(o.created).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" })} by ${o.customer}`;
      li.querySelector("ul").replaceChildren(...o.items.map((i) => {
        const x = document.createElement("li");
        x.textContent = `${i.quantity} × ${i.name}, ${money(i.price * i.quantity)}`;
        return x;
      }));
      return li;
    }));
  } catch {
    status.textContent = "Orders didn't load. Check that the orders service is running, then try again.";
  }
}

$("#lookup").addEventListener("submit", (e) => {
  e.preventDefault();
  loadOrders(new FormData(e.target).get("email").trim());
});

// ---------- views and dialog ----------
function route() {
  const orders = location.hash === "#orders";
  if (dlg.open) dlg.close();
  $("#view-shop").hidden = orders;
  $("#view-orders").hidden = !orders;
  $("#nav-shop").removeAttribute("aria-current");
  $("#nav-orders").removeAttribute("aria-current");
  $(orders ? "#nav-orders" : "#nav-shop").setAttribute("aria-current", "page");
  if (orders) {
    let saved = "";
    try { saved = localStorage.getItem("ajrak-email") || ""; } catch {}
    if (saved && !$("#lookup-email").value) { $("#lookup-email").value = saved; loadOrders(saved); }
  }
}
window.addEventListener("hashchange", route);

const dlg = $("#bag");
$("#open-bag").onclick = () => { $("#placed").hidden = true; render(); dlg.showModal(); };
$("#close-bag").onclick = () => dlg.close();
dlg.addEventListener("click", (e) => { if (e.target === dlg) dlg.close(); });
$("#see-orders").onclick = () => { dlg.close(); location.hash = "#orders"; };

heroCloth();
route();
loadCatalog();
