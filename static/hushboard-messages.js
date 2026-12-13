(() => {
    const app = document.querySelector("[data-dm-app]");
    const token = document.querySelector("#dm-socket-token");
    if (!app || !token) return;

    const live = app.querySelector("[data-dm-live]");
    const currentUrl = new URL(window.location.href);
    if (currentUrl.pathname.endsWith("/send/")) {
        currentUrl.pathname = currentUrl.pathname.slice(0, -"send/".length);
    }
    let socket;
    let refreshing = false;
    let refreshAgain = false;
    let stopped = false;
    const parser = new DOMParser();

    function scrollToLatest() {
        const stream = app.querySelector("[data-dm-stream][data-latest=true]");
        if (stream) stream.scrollTop = stream.scrollHeight;
    }

    function applyPage(nextPage, forceControls = false) {
        for (const selector of ["[data-dm-inbox]", "[data-dm-stream]", "[data-dm-controls]"]) {
            const current = app.querySelector(selector);
            const next = nextPage.querySelector(selector);
            if (!current || !next) continue;
            if (selector === "[data-dm-controls]") {
                if (!forceControls && current.dataset.state === next.dataset.state) continue;
            } else if (current.innerHTML === next.innerHTML) {
                continue;
            }

            const nearBottom = current.scrollHeight - current.scrollTop - current.clientHeight < 75;
            const previousScroll = current.scrollTop;
            current.replaceWith(next);
            if (selector === "[data-dm-stream]") {
                next.scrollTop = nearBottom && next.dataset.latest === "true" ? next.scrollHeight : previousScroll;
            }
        }
        if (forceControls) {
            const input = app.querySelector("[data-dm-send] textarea");
            if (input) input.focus();
            scrollToLatest();
        }
    }

    function readPage(response, html) {
        const page = parser.parseFromString(html, "text/html");
        if (response.redirected && !page.querySelector("[data-dm-app]")) {
            stopped = true;
            socket?.disconnect();
            if (live) live.textContent = "Sign in again to continue";
            throw new Error("Session ended");
        }
        if (!response.ok || !page.querySelector("[data-dm-app]")) throw new Error("Messages unavailable");
        return page;
    }

    async function refresh() {
        if (stopped) return;
        if (refreshing) {
            refreshAgain = true;
            return;
        }
        refreshing = true;
        try {
            const response = await fetch(currentUrl, { cache: "no-store", credentials: "same-origin" });
            applyPage(readPage(response, await response.text()));
        } catch {
            // The next event or periodic check can retry without losing the draft.
        } finally {
            refreshing = false;
            if (refreshAgain) {
                refreshAgain = false;
                refresh();
            }
        }
    }

    app.addEventListener("submit", async (event) => {
        const form = event.target.closest("[data-dm-send]");
        if (!form) return;
        event.preventDefault();
        const button = form.querySelector("button[type=submit]");
        if (button.disabled) return;
        button.disabled = true;
        const note = form.querySelector("[data-dm-error]");
        note.textContent = "";
        try {
            const response = await fetch(form.action, {
                method: "POST", body: new FormData(form), credentials: "same-origin",
            });
            applyPage(readPage(response, await response.text()), true);
        } catch {
            note.textContent = stopped ? "Sign in again to continue." : "Could not send. Try again.";
        } finally {
            button.disabled = false;
            refresh();
        }
    });

    scrollToLatest();
    if (live) {
        live.hidden = false;
        live.textContent = "Connecting…";
    }
    if (typeof window.io === "function") {
        socket = window.io({ auth: { token: JSON.parse(token.textContent) } });
        socket.on("connect", () => {
            if (live) live.textContent = "Live";
            refresh();
        });
        socket.on("messages:changed", refresh);
        socket.on("disconnect", () => {
            if (live && !stopped) live.textContent = "Reconnecting…";
        });
        socket.on("connect_error", () => {
            if (live && !stopped) live.textContent = "Checking for messages…";
        });
    } else if (live) {
        live.textContent = "Checking for messages…";
    }

    const timer = window.setInterval(() => {
        if (stopped) window.clearInterval(timer);
        else if (!document.hidden) refresh();
    }, 15000);
    document.addEventListener("visibilitychange", () => {
        if (!document.hidden) refresh();
    });
})();
