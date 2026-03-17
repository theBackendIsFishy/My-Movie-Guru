// // static/theme.js
// document.addEventListener("DOMContentLoaded", () => {
//   const toggle = document.getElementById("themeToggle");
//   const body = document.body;
//   const saved = localStorage.getItem("theme") || "dark";

//   if (saved === "light") {
//     body.classList.add("light-theme");
//     if (toggle) toggle.checked = true;
//   } else {
//     body.classList.remove("light-theme");
//     if (toggle) toggle.checked = false;
//   }

//   if (toggle) {
//     toggle.addEventListener("change", () => {
//       const mode = toggle.checked ? "light" : "dark";
//       body.classList.toggle("light-theme", mode === "light");
//       localStorage.setItem("theme", mode);
//     });
//   }
// });
