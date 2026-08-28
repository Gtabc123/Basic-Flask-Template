(() => {
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
    const revealElements = Array.from(document.querySelectorAll('[data-scroll-reveal]'));
    const fallbackSelectors = '.container > h2, .container > h3, .container > p, .container > form, .container > table';

    document.querySelectorAll(fallbackSelectors).forEach((element) => {
        if (!element.hasAttribute('data-scroll-reveal')) {
            element.setAttribute('data-scroll-reveal', '');
            revealElements.push(element);
        }
    });

    if (!revealElements.length || reducedMotion.matches) {
        return;
    }

    document.documentElement.classList.add('scroll-reveal-ready');

    let frameRequested = false;
    const clamp = (value, minimum, maximum) => Math.min(Math.max(value, minimum), maximum);

    const updateReveal = () => {
        frameRequested = false;
        const viewportHeight = window.innerHeight;
        const revealStart = viewportHeight * 1.18;
        const revealCenter = viewportHeight * 0.5;
        const revealEnd = viewportHeight * -0.18;

        revealElements.forEach((element) => {
            const bounds = element.getBoundingClientRect();
            const elementCenter = bounds.top + (bounds.height / 2);
            let progress;

            if (elementCenter >= revealCenter) {
                progress = 1 - ((elementCenter - revealCenter) / (revealStart - revealCenter));
            } else {
                progress = 1 - ((revealCenter - elementCenter) / (revealCenter - revealEnd));
            }

            progress = clamp(progress, 0, 1);
            const visibleProgress = 0.32 + (progress * 0.68);
            element.style.opacity = visibleProgress.toFixed(3);
            element.style.transform = `translate3d(0, ${((1 - progress) * 8).toFixed(2)}px, 0) scale(${(0.995 + (progress * 0.005)).toFixed(4)})`;
        });
    };

    const requestUpdate = () => {
        if (!frameRequested) {
            frameRequested = true;
            window.requestAnimationFrame(updateReveal);
        }
    };

    window.addEventListener('scroll', requestUpdate, { passive: true });
    window.addEventListener('resize', requestUpdate, { passive: true });
    updateReveal();
})();
