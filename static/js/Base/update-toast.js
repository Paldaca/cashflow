/**
 * CashFlow — toast global de actualización del sistema.
 * Persiste el cierre en el servidor por usuario mediante POST autenticado.
 */
(function () {
    function getCookie(name) {
        const prefix = name + '=';
        const parts = document.cookie ? document.cookie.split(';') : [];
        for (let i = 0; i < parts.length; i++) {
            const cookie = parts[i].trim();
            if (cookie.startsWith(prefix)) {
                return decodeURIComponent(cookie.slice(prefix.length));
            }
        }
        return '';
    }

    function initUpdateToast() {
        const toast = document.getElementById('systemUpdateToast');
        if (!toast) return;

        const closeBtn = toast.querySelector('[data-cf-dismiss="update-toast"]');
        if (!closeBtn) return;

        closeBtn.addEventListener('click', function () {
            const url = toast.getAttribute('data-dismiss-url');
            const csrfToken = toast.getAttribute('data-csrf-token') || getCookie('csrftoken');

            toast.classList.add('is-closing');
            window.setTimeout(function () { toast.remove(); }, 200);

            if (url) {
                fetch(url, {
                    method: 'POST',
                    headers: {
                        'X-CSRFToken': csrfToken,
                        'X-Requested-With': 'XMLHttpRequest'
                    },
                    credentials: 'same-origin',
                    keepalive: true
                }).catch(function () {
                    /* Si falla la red, en la próxima carga volverá a mostrarse hasta confirmarse. */
                });
            }
        });
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initUpdateToast);
    } else {
        initUpdateToast();
    }
})();
