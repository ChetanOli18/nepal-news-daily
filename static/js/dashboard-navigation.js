(function () {
    'use strict';

    const main = document.getElementById('dashboard-main');
    if (!main) return;

    let activeRequest = null;

    function updateNavigationState() {
        const currentUrl = new URL(window.location.href);
        document.querySelectorAll('#dash-sidebar a[href]').forEach(function (link) {
            const linkUrl = new URL(link.href, window.location.origin);
            const isActive = linkUrl.pathname === currentUrl.pathname
                && linkUrl.search === currentUrl.search;
            link.classList.toggle('bg-slate-800', isActive);
            link.classList.toggle('text-white', isActive);
            link.setAttribute('aria-current', isActive ? 'page' : 'false');
        });
    }

    function closeMobileSidebar() {
        const sidebar = document.getElementById('dash-sidebar');
        if (sidebar && window.matchMedia('(max-width: 1023px)').matches) {
            sidebar.classList.add('-translate-x-full');
        }
    }

    function runScripts(container) {
        const scripts = Array.from(container.querySelectorAll('script'));
        return scripts.reduce(function (promise, oldScript) {
            return promise.then(function () {
                const script = document.createElement('script');
                for (const attribute of oldScript.attributes) {
                    script.setAttribute(attribute.name, attribute.value);
                }
                script.textContent = oldScript.textContent;

                if (script.src) {
                    const loaded = new Promise(function (resolve, reject) {
                        script.addEventListener('load', resolve, { once: true });
                        script.addEventListener('error', function () {
                            reject(new Error('Could not load dashboard page script: ' + script.src));
                        }, { once: true });
                    });
                    oldScript.replaceWith(script);
                    return loaded;
                }

                try {
                    oldScript.remove();
                    new Function(script.textContent).call(window);
                    return undefined;
                } catch (error) {
                    return Promise.reject(error);
                }
            });
        }, Promise.resolve());
    }

    async function navigate(url, addHistory) {
        if (activeRequest) activeRequest.abort();
        const requestController = new AbortController();
        activeRequest = requestController;
        main.setAttribute('aria-busy', 'true');
        main.classList.add('opacity-60');

        try {
            const response = await fetch(url, {
                credentials: 'same-origin',
                headers: { Accept: 'text/html' },
                signal: requestController.signal,
            });
            const responseUrl = new URL(response.url);
            const html = await response.text();
            const nextDocument = new DOMParser().parseFromString(html, 'text/html');
            const nextMain = nextDocument.getElementById('dashboard-main');

            if (!response.ok || !nextMain || responseUrl.origin !== window.location.origin) {
                window.location.assign(response.url);
                return;
            }

            const nextScripts = nextDocument.getElementById('dashboard-page-scripts');
            main.innerHTML = nextMain.innerHTML;
            const currentScripts = document.getElementById('dashboard-page-scripts');
            if (currentScripts) {
                currentScripts.innerHTML = nextScripts ? nextScripts.innerHTML : '';
            }
            document.title = nextDocument.title;

            if (addHistory) {
                window.history.pushState({ dashboard: true }, '', responseUrl.pathname + responseUrl.search + responseUrl.hash);
            }

            await runScripts(main);
            if (currentScripts) await runScripts(currentScripts);
            updateNavigationState();
            closeMobileSidebar();
            window.scrollTo(0, 0);
        } catch (error) {
            if (error.name !== 'AbortError') {
                window.location.assign(url);
            }
        } finally {
            main.removeAttribute('aria-busy');
            main.classList.remove('opacity-60');
            if (activeRequest === requestController) activeRequest = null;
        }
    }

    document.addEventListener('click', function (event) {
        const actionButton = event.target.closest('[data-article-action]');
        if (actionButton) {
            const action = actionButton.dataset.articleAction;
            const id = actionButton.dataset.articleId;
            const title = actionButton.dataset.articleTitle || '';
            const descriptions = {
                delete: "Move article to trash: '" + title + "'?",
                restore: "Restore article from trash: '" + title + "'?",
                purge: "PERMANENT DELETE WARNING: This action cannot be undone. Permanently delete article: '" + title + "'?",
            };
            if (!window.confirm(descriptions[action] || 'Continue with this action?')) return;
            event.preventDefault();
            const actionForm = document.getElementById('action-form');
            if (actionForm) {
                const routes = { delete: 'delete', restore: 'restore', purge: 'purge' };
                actionForm.action = '/dashboard/news/' + routes[action] + '/' + id + '/';
                actionForm.submit();
            }
            return;
        }

        if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
        const link = event.target.closest('a[href]');
        if (!link || link.target || link.hasAttribute('download')) return;

        const targetUrl = new URL(link.href, window.location.href);
        if (targetUrl.origin !== window.location.origin || !targetUrl.pathname.startsWith('/dashboard/')) return;

        event.preventDefault();
        navigate(targetUrl.href, true);
    });

    window.addEventListener('popstate', function () {
        navigate(window.location.href, false);
    });

    document.addEventListener('submit', function (event) {
        const form = event.target;
        if (form.method.toLowerCase() !== 'get' || form.target) return;
        const targetUrl = new URL(form.action, window.location.href);
        if (targetUrl.origin !== window.location.origin || !targetUrl.pathname.startsWith('/dashboard/')) return;

        const params = new URLSearchParams(new FormData(form));
        targetUrl.search = params.toString();
        event.preventDefault();
        navigate(targetUrl.href, true);
    });

    updateNavigationState();
})();
