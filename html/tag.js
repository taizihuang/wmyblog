const TAG_API_URL = '/api/tag';

function isEditMode() {
    const value = new URLSearchParams(window.location.search).get('edit');
    return value !== null && value.toLowerCase() === 'true';
}

if (document.documentElement && isEditMode()) {
    document.documentElement.classList.add('edit-mode');
}

function enter(e, el) {
    if (e.key === 'Enter' || e.keyCode === 13) {
        update(el);
    }
}

function showTagFeedback(el, error) {
    const input = el && el.jquery ? el[0] : el;
    if (!input) return;

    const li = input.closest('.LI');
    const user = li ? li.querySelector('.USER') : null;
    const target = user || li || input.closest('.SEARCH_RESULT') || input.parentElement;
    if (!target) return;

    const alertEl = document.createElement('div');
    alertEl.className = 'alert alert-success';
    alertEl.textContent = error ? '修改失败，请确认本地标签服务正在运行' : '修改成功';
    target.prepend(alertEl);

    setTimeout(() => {
        alertEl.style.transition = 'opacity 0.3s';
        alertEl.style.opacity = '0';
        setTimeout(() => alertEl.remove(), 300);
    }, 1500);
}

async function update(el) {
    const input = el && el.jquery ? el[0] : el;
    if (!input) return;

    const tag = input.value.trim();
    const md5 = input.dataset.md5 || input.getAttribute('data-md5');
    if (!tag || !md5) return;

    try {
        const response = await fetch(TAG_API_URL, {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({md5: md5, tag: tag}),
        });
        if (!response.ok) {
            throw new Error('Tag update failed: ' + response.status);
        }
        document.querySelectorAll('input[data-md5]').forEach((other) => {
            if (other.dataset.md5 === md5) {
                other.value = tag;
            }
        });
        showTagFeedback(input, null);
    } catch (error) {
        console.error(error);
        showTagFeedback(input, error);
    }
}
