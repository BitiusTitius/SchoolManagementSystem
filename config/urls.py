from django.contrib import admin
from django.urls import path

from users.views import login_view, logout_view
from dashboard.views import (
    dashboard, role_home, student_portal, student_submission, student_file_download,
    guardian_portal, teacher_portal,
)
from school.views import (
    student_list,
    student_create,
    role_list,
    account_create,
    account_detail,
    account_edit,
    account_toggle_active,
    student_guardians,
    student_guardian_remove,
    guardian_student_add,
    academic_list,
    academic_create,
    academic_edit,
    placement_list,
    placement_create,
    placement_edit,
    teaching_list,
    teaching_create,
    teaching_edit,
    attendance_list,
    attendance_bulk,
    assessment_list,
    assessment_create,
    assessment_edit,
    submission_list,
    grade_edit,
    teacher_attendance,
    teacher_assessment_create,
    teacher_submission_list,
    teacher_grade_edit,
    tuition_list,
    tuition_generate,
    payment_create,
    payment_list,
    guardian_tuition_payment,
)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", login_view, name="login"),
    path("dashboard/", dashboard, name="dashboard"),
    path("home/", role_home, name="role_home"),
    path("portal/student/", student_portal, name="student_portal"),
    path("portal/student/submissions/<int:submission_id>/", student_submission, name="student_submission"),
    path("portal/student/submissions/<int:submission_id>/download/", student_file_download, name="student_file_download"),
    path("submissions/<int:submission_id>/download/", student_file_download, name="submission_file_download"),
    path("portal/guardian/", guardian_portal, name="guardian_portal"),
    path("portal/guardian/tuition/<int:tuition_id>/pay/", guardian_tuition_payment, name="guardian_tuition_payment"),
    path("portal/teacher/", teacher_portal, name="teacher_portal"),
    path("portal/teacher/attendance/", teacher_attendance, name="teacher_attendance"),
    path("portal/teacher/assessments/create/", teacher_assessment_create, name="teacher_assessment_create"),
    path("portal/teacher/assessments/<int:assessment_id>/submissions/", teacher_submission_list, name="teacher_submission_list"),
    path("portal/teacher/submissions/<int:submission_id>/grade/", teacher_grade_edit, name="teacher_grade_edit"),
    path("logout/", logout_view, name="logout"),

    # Account management
    path("students/", student_list, name="student_list"),
    path("students/create/", student_create, name="student_create"),
    path("people/<str:role>/", role_list, name="role_list"),
    path("people/<str:role>/create/", account_create, name="account_create"),
    path("people/<str:role>/<str:number>/", account_detail, name="account_detail"),
    path("people/<str:role>/<str:number>/edit/", account_edit, name="account_edit"),
    path("people/guardians/<str:number>/students/add/",
         guardian_student_add, name="guardian_student_add"),
    path("people/<str:role>/<str:number>/toggle-active/",
         account_toggle_active, name="account_toggle_active"),
    path("students/<str:number>/guardians/",
         student_guardians, name="student_guardians"),
    path("students/<str:number>/guardians/<str:guardian_number>/remove/",
         student_guardian_remove, name="student_guardian_remove"),

    # Academic management
    path("academics/<str:module>/",
         academic_list, name="academic_list"),
    path("academics/<str:module>/create/",
         academic_create, name="academic_create"),
    path("academics/<str:module>/<str:identifier>/edit/",
         academic_edit, name="academic_edit"),
    # Class placements
    path("placements/", placement_list, name="placement_list"),
    path("placements/create/", placement_create, name="placement_create"),
    path("placements/<int:placement_id>/edit/", placement_edit, name="placement_edit"),

    # Teaching assignments
    path("teaching/", teaching_list, name="teaching_list"),
    path("teaching/create/", teaching_create, name="teaching_create"),
    path("teaching/<int:teaching_id>/edit/", teaching_edit, name="teaching_edit"),
    path("attendance/", attendance_list, name="attendance_list"),
    path("attendance/bulk/", attendance_bulk, name="attendance_bulk"),
    # Assessments and grades
    path("assessments/", assessment_list, name="assessment_list"),
    path("assessments/create/", assessment_create, name="assessment_create"),
    path("assessments/<int:assessment_id>/edit/", assessment_edit, name="assessment_edit"),
    path("assessments/<int:assessment_id>/submissions/", submission_list, name="submission_list"),
    path("submissions/<int:submission_id>/grade/", grade_edit, name="grade_edit"),
    # Tuition and payments
    path("tuition/", tuition_list, name="tuition_list"),
    path("tuition/generate/", tuition_generate, name="tuition_generate"),
    path("tuition/<int:tuition_id>/payment/", payment_create, name="payment_create"),
    path("payments/", payment_list, name="payment_list"),
]



