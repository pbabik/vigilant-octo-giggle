(function () {
  "use strict";

  // Confirm before deleting a recipe
  document.querySelectorAll("form[data-confirm-delete]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      const message = form.getAttribute("data-confirm-delete") || "Delete this recipe?";
      if (!window.confirm(message)) {
        event.preventDefault();
      }
    });
  });

  // Dynamic ingredient list builder
  const ingredientsList = document.getElementById("ingredients-list");
  const addIngredientBtn = document.getElementById("add-ingredient-btn");

  function createIngredientRow(value = "") {
    const row = document.createElement("div");
    row.className = "ingredient-row";

    const input = document.createElement("input");
    input.type = "text";
    input.name = "ingredients[]";
    input.className = "text-input ingredient-input";
    input.placeholder = "e.g. 1 tsp sea salt";
    input.value = value;

    const removeBtn = document.createElement("button");
    removeBtn.type = "button";
    removeBtn.className = "btn-icon remove-ingredient-btn";
    removeBtn.setAttribute("aria-label", "Remove ingredient");
    removeBtn.title = "Remove ingredient";
    removeBtn.textContent = "\u00d7";

    row.appendChild(input);
    row.appendChild(removeBtn);
    return { row, input };
  }

  if (ingredientsList && addIngredientBtn) {
    addIngredientBtn.addEventListener("click", () => {
      const { row, input } = createIngredientRow();
      ingredientsList.appendChild(row);
      input.focus();
    });

    ingredientsList.addEventListener("click", (event) => {
      const removeBtn = event.target.closest(".remove-ingredient-btn");
      if (!removeBtn) return;

      const rows = ingredientsList.querySelectorAll(".ingredient-row");
      const row = removeBtn.closest(".ingredient-row");
      if (rows.length > 1 && row) {
        row.remove();
      } else if (row) {
        const input = row.querySelector("input");
        if (input) {
          input.value = "";
          input.focus();
        }
      }
    });

    ingredientsList.addEventListener("keydown", (event) => {
      if (event.key === "Enter" && event.target.classList.contains("ingredient-input")) {
        event.preventDefault();
        const { row, input } = createIngredientRow();
        const currentRow = event.target.closest(".ingredient-row");
        if (currentRow && currentRow.nextSibling) {
          ingredientsList.insertBefore(row, currentRow.nextSibling);
        } else {
          ingredientsList.appendChild(row);
        }
        input.focus();
      }
    });

    ingredientsList.addEventListener("paste", (event) => {
      if (!event.target.classList.contains("ingredient-input")) return;
      const text = event.clipboardData?.getData("text") || "";
      const lines = text
        .split(/\r?\n/)
        .map((line) => line.trim())
        .filter(Boolean);
      if (lines.length <= 1) return;

      event.preventDefault();
      const targetInput = event.target;
      const currentRow = targetInput.closest(".ingredient-row");
      targetInput.value = lines[0];
      let anchor = currentRow;

      for (let i = 1; i < lines.length; i += 1) {
        const { row } = createIngredientRow(lines[i]);
        if (anchor && anchor.nextSibling) {
          ingredientsList.insertBefore(row, anchor.nextSibling);
        } else {
          ingredientsList.appendChild(row);
        }
        anchor = row;
      }
    });
  }

  // Inline expandable tag creation inside recipe form
  const tagPicker = document.getElementById("tag-picker");
  const newTagInput = document.getElementById("new-tag-input");
  const addTagBtn = document.getElementById("add-tag-btn");
  const tagFeedback = document.getElementById("tag-feedback");

  function setTagFeedback(message, isError = false) {
    if (!tagFeedback) return;
    tagFeedback.textContent = message;
    tagFeedback.classList.toggle("is-error", isError);
  }

  function upsertAndSelectTag(tag) {
    if (!tagPicker) return;
    const existingInput = tagPicker.querySelector(
      `input[name="tag_ids"][value="${CSS.escape(String(tag.id))}"]`
    );
    if (existingInput) {
      existingInput.checked = true;
      return;
    }

    const label = document.createElement("label");
    label.className = "tag-option";

    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.name = "tag_ids";
    checkbox.value = String(tag.id);
    checkbox.checked = true;

    const span = document.createElement("span");
    span.textContent = tag.name;

    label.appendChild(checkbox);
    label.appendChild(span);
    tagPicker.appendChild(label);
  }

  async function addInlineTags() {
    if (!newTagInput) return;
    const raw = newTagInput.value.trim();
    if (!raw) {
      setTagFeedback("Enter a tag name first.", true);
      newTagInput.focus();
      return;
    }

    const names = raw
      .split(",")
      .map((part) => part.trim())
      .filter(Boolean);

    if (names.length === 0) {
      setTagFeedback("Enter a valid tag name.", true);
      return;
    }

    addTagBtn.disabled = true;
    try {
      const addedNames = [];
      for (const name of names) {
        const response = await fetch("/api/tags", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ name }),
        });
        const data = await response.json();
        if (!response.ok) {
          throw new Error(data.error || "Could not add tag.");
        }
        upsertAndSelectTag(data.tag);
        addedNames.push(data.tag.name);
      }

      newTagInput.value = "";
      setTagFeedback(`Selected tag${addedNames.length > 1 ? "s" : ""}: ${addedNames.join(", ")}`);
      newTagInput.focus();
    } catch (error) {
      setTagFeedback(error.message || "Failed to add tag.", true);
    } finally {
      addTagBtn.disabled = false;
    }
  }

  if (addTagBtn && newTagInput) {
    addTagBtn.addEventListener("click", addInlineTags);
    newTagInput.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        addInlineTags();
      }
    });
  }
})();
