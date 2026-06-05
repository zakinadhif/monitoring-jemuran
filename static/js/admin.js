/* admin.js - Admin panel interactions */
"use strict";

document.addEventListener('DOMContentLoaded', () => {
  // Delete confirmation dialog
  const deleteForm = document.getElementById('delete-form');
  if (deleteForm) {
    deleteForm.addEventListener('submit', (e) => {
      const days = document.getElementById('delete-days').value;
      const msg = `Hapus semua data lebih dari ${days} hari yang lalu?\nTindakan ini tidak dapat dibatalkan.`;
      if (!confirm(msg)) {
        e.preventDefault();
      }
    });
  }

  // Update threshold diagram dynamically as user types
  const inputHujan   = document.getElementById('input-threshold-hujan');
  const inputGerimis = document.getElementById('input-threshold-gerimis');
  if (inputHujan && inputGerimis) {
    function updateDiagram() {
      const th = Math.max(0, Math.min(1023, parseInt(inputHujan.value)   || 0));
      const tg = Math.max(0, Math.min(1023, parseInt(inputGerimis.value) || 0));
      const segHujan   = document.getElementById('seg-hujan');
      const segGerimis = document.getElementById('seg-gerimis');
      const segCerah   = document.getElementById('seg-cerah');
      const labelTh    = document.getElementById('label-th');
      const labelTg    = document.getElementById('label-tg');
      if (!segHujan) return;
      const total = 1023;
      segHujan.style.flex   = th;
      segGerimis.style.flex = Math.max(0, tg - th);
      segCerah.style.flex   = Math.max(0, total - tg);
      if (labelTh) labelTh.textContent = th;
      if (labelTg) labelTg.textContent = tg;
    }
    inputHujan.addEventListener('input', updateDiagram);
    inputGerimis.addEventListener('input', updateDiagram);
  }

  // Auto-dismiss flash messages after 4 s
  document.querySelectorAll('.flash').forEach(el => {
    setTimeout(() => { el.style.opacity = '0'; el.style.transition = 'opacity .5s'; }, 4000);
    setTimeout(() => el.remove(), 4500);
  });
});
