document.addEventListener("DOMContentLoaded", () => {
  const signupForm = document.querySelector(".auth-form");
  const roleOptions = document.querySelectorAll('input[name="account_type"]');
  const sellerFields = document.querySelector("[data-seller-fields]");
  const socialForms = document.querySelectorAll("[data-social-form]");

  function syncSellerFields() {
    const selectedRole = document.querySelector(
      'input[name="account_type"]:checked',
    );
    const isSeller = selectedRole?.value === "seller";

    if (sellerFields) {
      sellerFields.hidden = !isSeller;
    }

    socialForms.forEach((form) => {
      form.querySelector("[data-social-role]").value = isSeller
        ? "seller"
        : "customer";
      form.querySelector("[data-social-shop]").value =
        signupForm?.elements.shop_name?.value ?? "";
      form.querySelector("[data-social-category]").value =
        signupForm?.elements.shop_category?.value ?? "";
    });
  }

  roleOptions.forEach((input) =>
    input.addEventListener("change", syncSellerFields),
  );
  signupForm?.elements.shop_name?.addEventListener("input", syncSellerFields);
  signupForm?.elements.shop_category?.addEventListener(
    "change",
    syncSellerFields,
  );
  syncSellerFields();
});
