document.querySelectorAll('[data-tab]').forEach(button => button.addEventListener('click', () => {
  document.querySelectorAll('[data-tab], .auth-form').forEach(item => item.classList.remove('active'));
  button.classList.add('active'); document.getElementById(button.dataset.tab).classList.add('active');
}));
document.querySelectorAll('[data-modal]').forEach(button => button.addEventListener('click', () => document.getElementById(button.dataset.modal).classList.add('show')));
document.querySelectorAll('[data-close]').forEach(button => button.addEventListener('click', () => button.closest('.modal').classList.remove('show')));
document.querySelectorAll('.upload-zone input').forEach(input => input.addEventListener('change', () => { if(input.files[0]) input.nextElementSibling.firstChild.textContent = ` ${input.files[0].name} `; }));
