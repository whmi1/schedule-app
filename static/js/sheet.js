/*
 * Шторка снизу для быстрого просмотра занятия.
 *
 * Ссылки с атрибутом data-sheet открываются не переходом на страницу,
 * а в <dialog>: содержимое карточки подгружается с сервера (?partial=1).
 * Если браузер не умеет <dialog> или запрос не удался — работает обычный
 * переход по ссылке на полную страницу карточки.
 */
(function () {
  var dialog = document.getElementById("sheet");
  if (!dialog || typeof dialog.showModal !== "function") return;

  var body = dialog.querySelector(".sheet-body");

  document.addEventListener("click", function (event) {
    var link = event.target.closest("a[data-sheet]");
    if (!link) return;
    event.preventDefault();

    var url = new URL(link.href, location.href);
    url.searchParams.set("partial", "1");
    url.searchParams.set("next", location.pathname);

    fetch(url, { credentials: "same-origin" })
      .then(function (response) {
        if (!response.ok) throw new Error("HTTP " + response.status);
        return response.text();
      })
      .then(function (html) {
        body.innerHTML = html;
        dialog.showModal();
      })
      .catch(function () {
        location.href = link.href;
      });
  });

  // Закрытие по кнопке и по нажатию на затемнённый фон.
  dialog.querySelector("[data-sheet-close]").addEventListener("click", function () {
    dialog.close();
  });
  dialog.addEventListener("click", function (event) {
    if (event.target === dialog) dialog.close();
  });
})();