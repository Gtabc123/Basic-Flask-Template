(() => {
    document.querySelectorAll('[data-gallery]').forEach((gallery) => {
        const mainImage = gallery.parentElement.querySelector('[data-gallery-main]');
        const thumbnails = gallery.querySelectorAll('[data-gallery-image]');

        if (!mainImage || !thumbnails.length) {
            return;
        }

        thumbnails.forEach((thumbnail) => {
            thumbnail.addEventListener('click', () => {
                mainImage.src = thumbnail.dataset.galleryImage;
                mainImage.alt = thumbnail.dataset.galleryAlt;
                thumbnails.forEach((item) => item.classList.remove('gallery-thumbnail-active'));
                thumbnail.classList.add('gallery-thumbnail-active');
            });
        });
    });
})();
