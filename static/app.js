const menu = document.querySelector("#menu");
const nav = document.querySelector("#nav");
function toggleMenu(open) {
  nav.classList.toggle("open", open);
  menu.setAttribute("aria-expanded", String(open));
}
menu.addEventListener("click", () =>
  toggleMenu(!nav.classList.contains("open")),
);
nav.addEventListener("click", () => toggleMenu(false));
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") toggleMenu(false);
});
document.querySelectorAll(".remove").forEach((form) => {
  form.addEventListener("submit", (e) => {
    if (!confirm("Permanently delete this analysis and its report?"))
      e.preventDefault();
  });
});
const upload = document.querySelector("#upload");
if (upload) {
  const file = document.querySelector("#resume");
  const drop = document.querySelector("#drop");
  const button = document.querySelector("#submit");
  const original = button.innerHTML;
  function updateFile() {
    const item = file.files[0];
    let error = "";
    if (file.files.length > 1) error = "Select one resume at a time.";
    else if (item && !/\.(pdf|docx)$/i.test(item.name))
      error = "Choose a PDF or DOCX file.";
    else if (item && !item.size) error = "This file is empty.";
    else if (item && item.size > 5242880)
      error = "Choose a file no larger than 5 MB.";
    file.setCustomValidity(error);
    document.querySelector("#file-error").textContent = error;
    document.querySelector("#filename").textContent =
      item?.name || "Drag and drop your resume";
    document.querySelector("#browse").textContent = item
      ? "Replace file"
      : "Browse files";
  }
  file.addEventListener("change", updateFile);
  for (const event of ["dragover", "dragleave", "drop"]) {
    drop.addEventListener(event, (e) => {
      e.preventDefault();
      drop.classList.toggle("over", event === "dragover");
      if (event === "drop") {
        file.files = e.dataTransfer.files;
        updateFile();
      }
    });
  }
  upload.addEventListener("submit", () => {
    button.disabled = true;
    button.textContent = "Analyzing resume…";
    button.classList.add("busy");
  });
  window.addEventListener("pageshow", () => {
    button.disabled = false;
    button.classList.remove("busy");
    button.innerHTML = original;
    updateFile();
  });
}
