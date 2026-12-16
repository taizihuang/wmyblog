const popup = document.getElementById('selection-popup');
var searchText = "";

function handleSelection() {
    const selection = window.getSelection();
    const selectedText = selection.toString().trim();

    if (!selectedText) {
        popup.style.display = 'none';
        return;
    } else {
        searchText = selectedText;
    }

    try {
        const range = selection.getRangeAt(0);
        const rect = range.getBoundingClientRect();

        // 过滤掉宽高为0的纯光标点击
        if (rect.width === 0 && rect.height === 0) {
            popup.style.display = 'none';
            return;
        }

        const scrollTop = window.pageYOffset || document.documentElement.scrollTop;
        const scrollLeft = window.pageXOffset || document.documentElement.scrollLeft;

        // 1. 先临时显示获取弹窗的宽度
        popup.style.display = 'block';
        const popupWidth = popup.offsetWidth;
        const popupHeight = popup.offsetHeight;

        // 2. 计算理想的居中位置
        let left = rect.left + scrollLeft + (rect.width / 2) - (popupWidth / 2);
        let top = rect.top + scrollTop - popupHeight - 10; // 放在选区上方 10px

        // 3. 【关键】手机端屏幕边界防溢出处理
        const screenWidth = document.documentElement.clientWidth;
        const padding = 15; // 距离屏幕边缘的安全距离

        if (left < padding) {
            left = padding; // 靠左时贴住左侧边界
        } else if (left + popupWidth > screenWidth - padding) {
            left = screenWidth - popupWidth - padding; // 靠右时贴住右侧边界
        }

        // 如果文字太靠近顶部，导致弹窗超出屏幕上方，则改到选区下方显示
        if (rect.top - popupHeight - 10 < 0) {
            top = rect.bottom + scrollTop + 10;
        } else {
            top = rect.bottom + scrollTop + 10;
        }

        popup.style.left = `${left}px`;
        popup.style.top = `${top}px`;

    } catch (err) {
        popup.style.display = 'none';
    }
}

document.addEventListener('mouseup', function () {
    setTimeout(handleSelection, 100);
});

document.addEventListener('mousedown', function (e) {
    if (!popup.contains(e.target)) {
        popup.style.display = 'none';
    }
});

document.addEventListener('touchend', function () {
    setTimeout(handleSelection, 100);
});
document.addEventListener('touchstart', function (e) {
    if (!popup.contains(e.target)) {
        popup.style.display = 'none';
    }
});

popup.addEventListener('click', function () {
    const origin = window.location.origin;
    const targetUrl = `${origin}/search/?q=${encodeURIComponent(searchText)}`;
    window.open(targetUrl, '_blank');
    popup.style.display = 'none';
    window.getSelection().removeAllRanges();
});

(function () {
    var viewer = null;
    var viewerImage = null;
    var viewerStage = null;
    var sourceImage = null;
    var previousFocus = null;
    var fitWidth = 1;
    var fitHeight = 1;
    var zoom = 1;
    var ZOOM_STEP = 1.25;

    function applyZoom() {
        viewerImage.style.width = Math.max(1, Math.round(fitWidth * zoom)) + 'px';
        viewerImage.style.height = Math.max(1, Math.round(fitHeight * zoom)) + 'px';
    }

    function fitImage() {
        if (!sourceImage || !viewerImage || !viewerStage) return;
        var naturalWidth = sourceImage.naturalWidth || viewerImage.naturalWidth || 1;
        var naturalHeight = sourceImage.naturalHeight || viewerImage.naturalHeight || 1;
        var availableWidth = Math.max(viewerStage.clientWidth - 32, 1);
        var availableHeight = Math.max(viewerStage.clientHeight - 32, 1);
        var scale = Math.min(
            availableWidth / naturalWidth,
            availableHeight / naturalHeight,
            1
        );
        fitWidth = Math.max(1, naturalWidth * scale);
        fitHeight = Math.max(1, naturalHeight * scale);
        zoom = 1;
        viewerStage.scrollTop = 0;
        viewerStage.scrollLeft = 0;
        applyZoom();
    }

    function changeZoom(factor) {
        if (!viewer || !viewer.classList.contains('open')) return;
        zoom = Math.min(4, Math.max(.25, zoom * factor));
        applyZoom();
    }

    function closeViewer() {
        if (!viewer) return;
        viewer.classList.remove('open');
        document.body.classList.remove('IMAGE_POPUP_OPEN');
        viewerImage.removeAttribute('src');
        sourceImage = null;
        if (previousFocus && typeof previousFocus.focus === 'function') {
            previousFocus.focus();
        }
        previousFocus = null;
    }

    function handleViewerClick(event) {
        var button = event.target.closest('button[data-image-action]');
        if (button) {
            var action = button.getAttribute('data-image-action');
            if (action === 'zoom-in') {
                changeZoom(ZOOM_STEP);
            } else if (action === 'zoom-out') {
                changeZoom(1 / ZOOM_STEP);
            } else if (action === 'zoom-reset') {
                fitImage();
            } else if (action === 'close') {
                closeViewer();
            }
            return;
        }
        if (event.target === viewer || event.target === viewerStage) {
            closeViewer();
        }
    }

    function openViewer(image) {
        if (!viewer) {
            viewer = document.createElement('div');
            viewer.id = 'image-popup';
            viewer.className = 'IMAGE_POPUP';
            viewer.setAttribute('role', 'dialog');
            viewer.setAttribute('aria-modal', 'true');
            viewer.setAttribute('aria-label', '图片查看器');
            viewer.innerHTML =
                '<div class="IMAGE_POPUP_TOOLBAR" role="group" aria-label="图片缩放">' +
                    '<button type="button" class="IMAGE_POPUP_BTN" data-image-action="zoom-out" aria-label="缩小">−</button>' +
                    '<button type="button" class="IMAGE_POPUP_BTN" data-image-action="zoom-reset" aria-label="适应窗口">适应</button>' +
                    '<button type="button" class="IMAGE_POPUP_BTN" data-image-action="zoom-in" aria-label="放大">+</button>' +
                    '<button type="button" class="IMAGE_POPUP_BTN IMAGE_POPUP_CLOSE" data-image-action="close" aria-label="关闭图片查看器">×</button>' +
                '</div>' +
                '<div class="IMAGE_POPUP_STAGE"><img class="IMAGE_POPUP_IMAGE" alt=""></div>';
            document.body.appendChild(viewer);
            viewerImage = viewer.querySelector('.IMAGE_POPUP_IMAGE');
            viewerStage = viewer.querySelector('.IMAGE_POPUP_STAGE');
            viewer.addEventListener('click', handleViewerClick);
        }

        sourceImage = image;
        previousFocus = document.activeElement;
        viewerImage.src = image.currentSrc || image.src;
        viewerImage.alt = image.alt || '';
        viewer.classList.add('open');
        document.body.classList.add('IMAGE_POPUP_OPEN');
        fitImage();

        var closeButton = viewer.querySelector('[data-image-action="close"]');
        if (closeButton) closeButton.focus();
    }

    document.addEventListener('click', function (event) {
        if (!(event.target instanceof HTMLImageElement)) return;
        if (!event.target.closest('.POST')) return;
        if (viewer && viewer.contains(event.target)) return;
        event.preventDefault();
        openViewer(event.target);
    });

    document.addEventListener('keydown', function (event) {
        if (event.key === 'Escape' && viewer && viewer.classList.contains('open')) {
            closeViewer();
        }
    });
})();
