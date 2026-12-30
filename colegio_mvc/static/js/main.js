document.addEventListener("DOMContentLoaded", () => {
	const search = document.querySelector("[data-course-search]");
	if (search) {
		const cards = [...document.querySelectorAll("[data-course-card]")];
		const emptyState = document.querySelector("[data-course-filter-empty]");
		search.addEventListener("input", () => {
			const query = search.value.trim().toLocaleLowerCase();
			let visible = 0;
			for (const card of cards) {
				const matches = card.dataset.search.toLocaleLowerCase().includes(query);
				card.hidden = !matches;
				if (matches) visible += 1;
			}
			if (emptyState) emptyState.hidden = visible > 0;
		});
	}

	const roleSelect = document.querySelector("[data-role-select]");
	const accountForm = document.querySelector("[data-account-form]");
	if (!roleSelect || !accountForm) return;

	const updateRoleFields = () => {
		const role = roleSelect.selectedOptions[0]?.textContent.trim().toLocaleLowerCase() || "";
		const isStudent = role === "estudiante";
		for (const field of accountForm.querySelectorAll("[data-role-field]")) {
			const fieldRole = field.dataset.roleField;
			const visible = fieldRole === "base" ? !isStudent : fieldRole === role;
			field.hidden = !visible;
			for (const control of field.querySelectorAll("input, select, textarea")) {
				control.disabled = !visible;
				const initiallyRequired = control.hasAttribute("data-required") || control.hasAttribute("required");
				control.required = visible && initiallyRequired && !control.type?.includes("checkbox");
			}
		}
		const teacherPhone = accountForm.querySelector('[data-required-for="docente"]');
		if (teacherPhone) teacherPhone.required = role === "docente";
	};

	roleSelect.addEventListener("change", updateRoleFields);
	updateRoleFields();
});
