document.addEventListener('DOMContentLoaded', function() {
    const registerForm = document.getElementById('register-form');
    if (registerForm) {
        registerForm.addEventListener('submit', function(e) {
            const password = document.getElementById('password').value;
            const confirm = document.getElementById('confirm_password').value;

            if (password.length < 8) {
                e.preventDefault();
                showError('Пароль должен быть минимум 8 символов');
                return false;
            }

            if (password !== confirm) {
                e.preventDefault();
                showError('Пароли не совпадают');
                return false;
            }
        });
    }
});

function showError(message) {
    const oldErrors = document.querySelectorAll('.alert-danger');
    oldErrors.forEach(el => el.remove());

    const form = document.querySelector('form');
    const errorDiv = document.createElement('div');
    errorDiv.className = 'alert alert-danger';
    errorDiv.textContent = message;
    form.insertBefore(errorDiv, form.firstChild);
}

document.addEventListener('DOMContentLoaded', function() {
    const registerForm = document.getElementById('register-form');
    if (registerForm) {
        registerForm.addEventListener('submit', function(e) {
            const password = document.getElementById('password').value;
            const confirm = document.getElementById('confirm_password').value;

            if (password.length < 8) {
                e.preventDefault();
                alert('Пароль должен быть минимум 8 символов');
                return false;
            }

            if (password !== confirm) {
                e.preventDefault();
                alert('Пароли не совпадают');
                return false;
            }
        });
    }
});