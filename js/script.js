const header = document.querySelector(".site-header");
const menuToggle = document.querySelector(".menu-toggle");
const navLinks = document.querySelector(".nav-links");
const navPanel = document.querySelector(".nav-panel");

window.addEventListener("scroll", () => {
    header.classList.toggle("scrolled", window.scrollY > 20);
});

menuToggle.addEventListener("click", () => {
    const isOpen = menuToggle.getAttribute("aria-expanded") === "true";
    menuToggle.setAttribute("aria-expanded", String(!isOpen));
    navPanel.classList.toggle("active", !isOpen);
});

navLinks.querySelectorAll("a").forEach((link) => {
    link.addEventListener("click", () => {
        menuToggle.setAttribute("aria-expanded", "false");
        navPanel.classList.remove("active");
    });
});

const searchForm = document.querySelector(".nav-search");
const searchInput = document.querySelector("#site-search");

searchForm.addEventListener("submit", (event) => {
    event.preventDefault();
    const query = searchInput.value.trim().toLowerCase();
    if (!query) return;

    const sectionMap = [
        ["mehendi", "#services"],
        ["makeup", "#services"],
        ["decoration", "#services"],
        ["location", "#locations"],
        ["visakhapatnam", "#locations"],
        ["andhra pradesh", "#locations"],
        ["chennai", "#locations"],
        ["bengaluru", "#locations"],
        ["coimbatore", "#locations"],
        ["package", "#packages"],
        ["simple", "#packages"],
        ["classic", "#packages"],
        ["luxury", "#packages"],
        ["contact", "#contact"]
    ];

    const match = sectionMap.find(([word]) => query.includes(word));
    document.querySelector(match ? match[1] : "#services").scrollIntoView({ behavior: "smooth" });
});

const accountModal = document.querySelector("#account-modal");
const accountForm = document.querySelector("#account-form");
const accountTitle = document.querySelector("#account-title");
const authHeading = document.querySelector("#auth-heading");
const rolePickerView = document.querySelector(".role-picker-view");
const loginView = document.querySelector(".login-view");
const authRoleButtons = document.querySelectorAll("[data-auth-role]");
const formStatus = document.querySelector("#form-status");
const authNotice = document.querySelector("#auth-notice");
const accountNameField = document.querySelector("#name-field");
const businessField = document.querySelector("#business-field");
const serviceField = document.querySelector("#service-field");
const authSubmit = document.querySelector("#auth-submit");
let selectedAction = "login";
let selectedRole = "customer";

const cartModal = document.querySelector("#cart-modal");
const cartItemsElement = document.querySelector("#cart-items");
const cartEmptyElement = document.querySelector("#cart-empty");
const cartSummaryElement = document.querySelector("#cart-summary");
const cartCheckoutElement = document.querySelector("#cart-checkout");
const cartCountElement = document.querySelector("#cart-count");
const cartTotalElement = document.querySelector("#cart-total");
const cartMessageElement = document.querySelector("#cart-message");
const cartStorageKey = "velsa-event-cart";

function readCart() {
    const storedCart = localStorage.getItem(cartStorageKey);
    if (!storedCart) return [];
    try {
        const parsedCart = JSON.parse(storedCart);
        return Array.isArray(parsedCart) ? parsedCart : [];
    } catch (error) {
        if (error instanceof SyntaxError) {
            localStorage.removeItem(cartStorageKey);
            return [];
        }
        throw error;
    }
}

let cart = readCart();

function saveCart() {
    localStorage.setItem(cartStorageKey, JSON.stringify(cart));
    renderCart();
}

function formatCurrency(value) {
    return new Intl.NumberFormat("en-IN", {
        style: "currency",
        currency: "INR",
        maximumFractionDigits: 0
    }).format(value);
}

function renderCart() {
    cartItemsElement.replaceChildren();
    const itemCount = cart.reduce((total, item) => total + item.quantity, 0);
    const total = cart.reduce((sum, item) => sum + item.price * item.quantity, 0);
    cartCountElement.textContent = String(itemCount);
    cartEmptyElement.hidden = cart.length > 0;
    cartSummaryElement.hidden = cart.length === 0;
    cartCheckoutElement.hidden = cart.length === 0;
    cartTotalElement.textContent = formatCurrency(total);

    cart.forEach((item, index) => {
        const article = document.createElement("article");
        article.className = "cart-item";

        const details = document.createElement("div");
        const title = document.createElement("h3");
        title.textContent = item.name;
        const description = document.createElement("p");
        description.textContent = `${item.type} · ${formatCurrency(item.price)} each`;
        details.append(title, description);

        const controls = document.createElement("div");
        controls.className = "cart-item-controls";
        const decrease = document.createElement("button");
        decrease.type = "button";
        decrease.textContent = "−";
        decrease.setAttribute("aria-label", `Decrease ${item.name} quantity`);
        decrease.addEventListener("click", () => {
            if (item.quantity > 1) item.quantity -= 1;
            else cart.splice(index, 1);
            saveCart();
        });
        const quantity = document.createElement("span");
        quantity.textContent = String(item.quantity);
        const increase = document.createElement("button");
        increase.type = "button";
        increase.textContent = "+";
        increase.setAttribute("aria-label", `Increase ${item.name} quantity`);
        increase.addEventListener("click", () => {
            item.quantity += 1;
            saveCart();
        });
        controls.append(decrease, quantity, increase);

        const remove = document.createElement("button");
        remove.type = "button";
        remove.className = "cart-remove";
        remove.textContent = "Remove";
        remove.addEventListener("click", () => {
            cart.splice(index, 1);
            saveCart();
        });

        article.append(details, controls, remove);
        cartItemsElement.append(article);
    });
}

document.querySelectorAll("[data-cart-name]").forEach((button) => {
    button.addEventListener("click", () => {
        const name = button.dataset.cartName;
        const existingItem = cart.find((item) => item.name === name);
        if (existingItem) {
            existingItem.quantity += 1;
        } else {
            cart.push({
                name,
                price: Number(button.dataset.cartPrice),
                type: button.dataset.cartType,
                quantity: 1
            });
        }
        saveCart();
        cartModal.showModal();
    });
});

document.querySelector("#open-cart").addEventListener("click", () => cartModal.showModal());
document.querySelector("#close-cart").addEventListener("click", () => cartModal.close());

cartCheckoutElement.addEventListener("submit", () => {
    const summary = cart.map((item) => `${item.quantity} × ${item.name} (${item.type})`).join(", ");
    cartMessageElement.value = `Cart request: ${summary}. Estimated total: ${cartTotalElement.textContent}. Event date: ${cartCheckoutElement.elements.event_date.value}.`;
});

renderCart();

function showAccountView(action) {
    selectedAction = action === "register" ? "register" : "login";
    accountTitle.textContent = selectedAction === "register" ? "Create your account" : "Choose your account";
    rolePickerView.hidden = false;
    loginView.hidden = true;
    authRoleButtons.forEach((button) => {
        button.hidden = selectedAction === "register" && button.dataset.authRole === "admin";
    });
    accountModal.showModal();
}

document.querySelectorAll("[data-account-action]").forEach((button) => {
    button.addEventListener("click", () => showAccountView(button.dataset.accountAction));
});

authRoleButtons.forEach((button) => {
    button.addEventListener("click", () => {
        selectedRole = button.dataset.authRole;
        if (selectedRole === "admin") {
            if (selectedAction === "login") window.location.assign("/admin/login");
            return;
        }

        rolePickerView.hidden = true;
        loginView.hidden = false;
        authHeading.textContent = `${selectedRole[0].toUpperCase()}${selectedRole.slice(1)} ${selectedAction === "register" ? "Registration" : "Login"}`;
        authNotice.textContent = selectedAction === "register"
            ? selectedRole === "vendor"
                ? "Vendor registrations require admin approval before dashboard access."
                : "Create your customer account to book services and manage your events."
            : "Sign in to your Velsa account.";
        accountNameField.hidden = selectedAction !== "register" || selectedRole !== "customer";
        businessField.hidden = selectedAction !== "register" || selectedRole !== "vendor";
        serviceField.hidden = selectedAction !== "register" || selectedRole !== "vendor";
        accountNameField.querySelector("input").required = selectedAction === "register" && selectedRole === "customer";
        businessField.querySelector("input").required = selectedAction === "register" && selectedRole === "vendor";
        serviceField.querySelector("input").required = selectedAction === "register" && selectedRole === "vendor";
        authSubmit.textContent = selectedAction === "register" ? "Create account" : "Continue";
        formStatus.hidden = true;
        accountForm.reset();
    });
});

document.querySelector("[data-account-back]").addEventListener("click", () => {
    loginView.hidden = true;
    rolePickerView.hidden = false;
});

document.querySelector(".modal-close").addEventListener("click", () => accountModal.close());

accountForm.addEventListener("submit", (event) => {
    event.preventDefault();
    const formData = new FormData(accountForm);
    const payload = Object.fromEntries(formData.entries());
    payload.role = selectedRole;
    const endpoint = selectedAction === "register" ? "/api/auth/register" : "/api/auth/login";
    const csrfToken = document.querySelector('meta[name="csrf-token"]').content;

    fetch(endpoint, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": csrfToken
        },
        body: JSON.stringify(payload)
    })
        .then(async (response) => {
            const result = await response.json();
            if (!response.ok) throw new Error(result.error || "Unable to complete your request.");
            if (result.redirect) {
                window.location.assign(result.redirect);
                return;
            }
            formStatus.textContent = result.message;
            formStatus.hidden = false;
        })
        .catch((error) => {
            formStatus.textContent = error.message || "Unable to reach the server. Please try again.";
            formStatus.hidden = false;
        });
});

const wishlist = new Set();
function updateWishlist() {
    document.querySelector("#wishlist-count").textContent = String(wishlist.size);
}

document.querySelectorAll(".card-wishlist").forEach((button) => {
    button.addEventListener("click", (event) => {
        event.stopPropagation();
        const service = button.dataset.service;
        if (wishlist.has(service)) {
            wishlist.delete(service);
            button.classList.remove("saved");
            button.textContent = "♡";
        } else {
            wishlist.add(service);
            button.classList.add("saved");
            button.textContent = "♥";
        }
        updateWishlist();
    });
});

document.querySelectorAll(".wishlist-btn").forEach((button) => {
    button.addEventListener("click", () => document.querySelector("#services").scrollIntoView({ behavior: "smooth" }));
});

document.querySelectorAll(".service-card").forEach((card) => {
    const openService = () => {
        document.querySelector("#contact").scrollIntoView({ behavior: "smooth" });
    };
    card.addEventListener("click", (event) => {
        if (!event.target.closest(".card-wishlist")) openService();
    });
    card.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            openService();
        }
    });
});

document.querySelectorAll(".nav-search input").forEach((input) => {
    input.addEventListener("search", () => {
        if (!input.value) document.querySelector("#home").scrollIntoView({ behavior: "smooth" });
    });
});
