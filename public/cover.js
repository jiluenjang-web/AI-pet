// 封面：從網址或書籤打開時先顯示。這支在 <head> 直接執行（不是 module），畫面出現前就決定好，不會閃一下。
// 重新整理、從報告頁按「回到檢查頁」，都直接回到原本那一頁，不再被封面擋住。
(() => {
  const key = 'ai-pet-cover-passed';
  const root = document.documentElement;
  const [visit] = performance.getEntriesByType('navigation');
  const fromHere = document.referrer.startsWith(location.origin + '/');
  // 同一個分頁重新輸入網址算新的一次進站。
  if (visit?.type === 'navigate' && !fromHere) sessionStorage.removeItem(key);
  if (fromHere || sessionStorage.getItem(key)) return;
  root.classList.add('covered');
  document.addEventListener('DOMContentLoaded', () => {
    const start = document.querySelector('#cover-start');
    if (localStorage.getItem('ai-pet-session')) start.textContent = '繼續上次的檢查';
    start.addEventListener('click', () => {
      sessionStorage.setItem(key, '1');
      root.classList.remove('covered');
      scrollTo(0, 0);
      document.querySelector('header h1').focus({ preventScroll: true });
    });
  });
})();
