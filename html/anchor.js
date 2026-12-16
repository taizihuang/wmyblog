(function () {
    const toast = document.createElement('div');
    toast.className = 'ANCHOR_TOAST';
    toast.setAttribute('role', 'status');
    toast.setAttribute('aria-live', 'polite');
    document.body.appendChild(toast);

    let hideTimer;

    function showToast(message) {
        toast.textContent = message;
        toast.classList.add('show');
        window.clearTimeout(hideTimer);
        hideTimer = window.setTimeout(function () {
            toast.classList.remove('show');
        }, 1600);
    }

    function fallbackCopy(text) {
        const textarea = document.createElement('textarea');
        textarea.value = text;
        textarea.setAttribute('readonly', '');
        textarea.style.position = 'fixed';
        textarea.style.top = '-1000px';
        textarea.style.opacity = '0';
        document.body.appendChild(textarea);
        textarea.select();

        let copied = false;
        try {
            copied = document.execCommand('copy');
        } catch (error) {
            copied = false;
        }
        textarea.remove();
        return copied;
    }

    async function copy(text) {
        if (navigator.clipboard && window.isSecureContext) {
            try {
                await navigator.clipboard.writeText(text);
                return true;
            } catch (error) {
                // Fall back for browsers that block the async clipboard API.
            }
        }
        return fallbackCopy(text);
    }

    document.addEventListener('click', function (event) {
        if (!(event.target instanceof Element)) {
            return;
        }
        const anchor = event.target.closest('a.ANCHOR');
        if (!anchor) {
            return;
        }

        event.preventDefault();
        event.stopPropagation();

        const href = anchor.getAttribute('href') || '';
        const url = new URL(href, window.location.href).href;
        copy(url).then(function (copied) {
            showToast(copied ? '链接已复制' : '复制失败，请手动复制');
        });
    }, true);
})();
