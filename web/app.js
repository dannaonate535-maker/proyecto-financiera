document.getElementById('loanForm').addEventListener('submit', function (e) {
  e.preventDefault();

  const income = parseFloat(document.getElementById('person_income').value) || 1;
  const loanAmount = parseFloat(document.getElementById('loan_amnt').value) || 0;
  const defaultHistory = document.getElementById('cb_person_default_on_file').value;
  const intent = document.getElementById('loan_intent').value;

  // Calculamos el ratio préstamo / ingreso
  const ratio = (loanAmount / income);
  const ratioPercent = (ratio * 100).toFixed(1) + '%';

  const resultDiv = document.getElementById('result');
  const badge = document.getElementById('statusBadge');
  const title = document.getElementById('resultTitle');
  const message = document.getElementById('resultMessage');
  const ratioSpan = document.getElementById('ratioValue');
  const riskSpan = document.getElementById('riskLevel');

  ratioSpan.textContent = ratioPercent;

  // Lógica heurística para la simulación de la Sesión 1
  badge.className = 'status-indicator';

  if (defaultHistory === 'Y' || ratio > 0.45) {
    badge.classList.add('status-rejected');
    badge.textContent = 'Riesgo Alto · No Recomendado';
    title.textContent = 'Solicitud Denegada / Alto Riesgo de Impago';
    message.textContent = 'El solicitante presenta historial previo de impagos o un ratio de endeudamiento elevado sobre sus ingresos (' + ratioPercent + '). Prestar en estas condiciones supone un riesgo crediticio excesivo para la financiera.';
    riskSpan.textContent = 'Alto (Probabilidad de impago > 60%)';
  } else if (ratio > 0.25) {
    badge.classList.add('status-warning');
    badge.textContent = 'Riesgo Moderado · Revisión Manual';
    title.textContent = 'Solicitud en Revisión';
    message.textContent = 'El importe solicitado representa un porcentaje considerable de los ingresos. Se recomienda solicitar garantías adicionales antes de aprobar el crédito.';
    riskSpan.textContent = 'Medio (Probabilidad de impago 25%-40%)';
  } else {
    badge.classList.add('status-approved');
    badge.textContent = 'Aprobado · Bajo Riesgo';
    title.textContent = 'Solicitud Aprobada';
    message.textContent = 'El perfil del solicitante presenta una carga financiera saludable (' + ratioPercent + ' de los ingresos) y buen historial crediticio. Se considera una inversión con bajo riesgo para la financiera.';
    riskSpan.textContent = 'Bajo (Probabilidad de impago < 15%)';
  }

  resultDiv.classList.remove('hidden');
  resultDiv.scrollIntoView({ behavior: 'smooth' });
});
