
document.addEventListener("DOMContentLoaded", function () {
    const accountType = document.getElementById("id_account_type");

    if (!accountType) {
        return;
    }

    const studentFields = [
        "student_id",
        "admission_year",
        "year",
        "current_semester"
    ];

    const departmentFields = ["department"];

    function getFieldRow(fieldName) {
        const field = document.getElementById("id_" + fieldName);

        if (!field) {
            return null;
        }

        return (
            field.closest(".form-row") ||
            field.closest(".field-" + fieldName) ||
            field.parentElement.parentElement
        );
    }

    function showField(fieldName, visible) {
        const row = getFieldRow(fieldName);

        if (row) {
            row.style.display = visible ? "" : "none";
        }
    }

    function updateAccountFields() {
        const selectedType = accountType.value;

        studentFields.forEach(function (field) {
            showField(field, selectedType === "STUDENT");
        });

        departmentFields.forEach(function (field) {
            showField(
                field,
                selectedType === "STUDENT" ||
                selectedType === "STAFF"
            );
        });

        // Phone is visible for every account type.
        showField("phone", true);
    }

    accountType.addEventListener("change", updateAccountFields);

    updateAccountFields();
});
