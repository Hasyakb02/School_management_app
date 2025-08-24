// script.js - Main JavaScript for School Management System

// Initialize tooltips
document.addEventListener('DOMContentLoaded', function() {
    // Enable Bootstrap tooltips
    var tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'))
    var tooltipList = tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl)
    })
    
    // Enable Bootstrap popovers
    var popoverTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="popover"]'))
    var popoverList = popoverTriggerList.map(function (popoverTriggerEl) {
        return new bootstrap.Popover(popoverTriggerEl)
    })
    
    // Handle form submissions with confirmation
    const deleteForms = document.querySelectorAll('.delete-form')
    deleteForms.forEach(form => {
        form.addEventListener('submit', function(e) {
            if (!confirm('Are you sure you want to delete this item?')) {
                e.preventDefault()
            }
        })
    })
    
    // Handle bulk upload preview
    const bulkUploadInput = document.getElementById('bulkUploadInput')
    if (bulkUploadInput) {
        bulkUploadInput.addEventListener('change', function() {
            const fileName = this.files[0]?.name || 'No file chosen'
            document.getElementById('fileLabel').textContent = fileName
        })
    }
    
    // Calculate total score automatically
    const caScoreInputs = document.querySelectorAll('input[name="ca_score"]')
    const examScoreInputs = document.querySelectorAll('input[name="exam_score"]')
    
    function calculateTotal() {
        const caScore = parseFloat(this.dataset.targetCa) || parseFloat(document.getElementById(this.dataset.targetCa)?.value) || 0
        const examScore = parseFloat(this.dataset.targetExam) || parseFloat(document.getElementById(this.dataset.targetExam)?.value) || 0
        const totalElement = document.getElementById(this.dataset.targetTotal)
        
        if (totalElement) {
            totalElement.value = caScore + examScore
        }
    }
    
    caScoreInputs.forEach(input => {
        input.addEventListener('input', calculateTotal)
        input.dataset.targetTotal = input.id.replace('ca_score', 'total_score')
        input.dataset.targetExam = input.id.replace('ca_score', 'exam_score')
    })
    
    examScoreInputs.forEach(input => {
        input.addEventListener('input', calculateTotal)
        input.dataset.targetTotal = input.id.replace('exam_score', 'total_score')
        input.dataset.targetCa = input.id.replace('exam_score', 'ca_score')
    })
    
    // Results filtering
    const classFilter = document.getElementById('classFilter')
    const termFilter = document.getElementById('termFilter')
    const sessionFilter = document.getElementById('sessionFilter')
    
    if (classFilter && termFilter && sessionFilter) {
        function filterResults() {
            const classId = classFilter.value
            const term = termFilter.value
            const session = sessionFilter.value
            
            if (classId && term && session) {
                window.location.href = `/results?class_id=${classId}&term=${term}&session=${session}`
            }
        }
        
        classFilter.addEventListener('change', filterResults)
        termFilter.addEventListener('change', filterResults)
        sessionFilter.addEventListener('change', filterResults)
    }
    
    // Auto-dismiss alerts after 5 seconds
    const alerts = document.querySelectorAll('.alert:not(.alert-permanent)')
    alerts.forEach(alert => {
        setTimeout(() => {
            bootstrap.Alert.getOrCreateInstance(alert).close()
        }, 5000)
    })
    
    // Print results functionality
    const printResultsBtn = document.getElementById('printResultsBtn')
    if (printResultsBtn) {
        printResultsBtn.addEventListener('click', function() {
            window.print()
        })
    }
})

// Utility function to format Nigerian currency
function formatNaira(amount) {
    return '₦' + parseFloat(amount).toLocaleString('en-NG', {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    })
}

// Utility function to validate Nigerian phone numbers
function validateNGPhone(phone) {
    const regex = /^(\+234|0)[7-9][0-1]\d{8}$/
    return regex.test(phone)
}

// Image preview for uploads
function previewImage(input, previewId) {
    const preview = document.getElementById(previewId)
    const file = input.files[0]
    
    if (file) {
        const reader = new FileReader()
        
        reader.addEventListener('load', function() {
            preview.src = reader.result
            preview.style.display = 'block'
        })
        
        reader.readAsDataURL(file)
    }
}