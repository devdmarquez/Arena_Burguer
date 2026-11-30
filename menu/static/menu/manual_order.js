(() => {
  const items = document.getElementById('manual-items');
  const total = document.getElementById('id_form-TOTAL_FORMS');
  const template = document.getElementById('manual-item-template');
  const add = document.getElementById('manual-add-item');
  const fulfillment = document.getElementById('id_fulfillment');
  const deliveryFields = document.querySelectorAll('[data-manual-delivery]');

  function updateDeliveryFields() {
    const isDelivery = fulfillment.value === 'delivery';
    for (const group of deliveryFields) {
      group.hidden = !isDelivery;
      group.querySelector('input').disabled = !isDelivery;
    }
  }

  fulfillment.addEventListener('change', updateDeliveryFields);
  window.addEventListener('pageshow', updateDeliveryFields);
  updateDeliveryFields();

  add.addEventListener('click', () => {
    const reusable = [...items.querySelectorAll('.manual-item')].find(row => row.hidden);
    if (reusable) {
      for (const field of reusable.querySelectorAll('input, select')) {
        if (field.type === 'checkbox') field.checked = false;
        else field.value = field.name.endsWith('-qty') ? '1' : '';
      }
      reusable.hidden = false;
      reusable.querySelector('select').focus();
      return;
    }
    const index = Number(total.value);
    if (index >= 50) return;
    items.insertAdjacentHTML('beforeend', template.innerHTML.replaceAll('__prefix__', index));
    total.value = index + 1;
    items.lastElementChild.querySelector('select').focus();
  });

  items.addEventListener('change', event => {
    if (event.target.name?.endsWith('-DELETE') && event.target.checked) {
      event.target.closest('.manual-item').hidden = true;
      add.focus();
    }
  });
})();
