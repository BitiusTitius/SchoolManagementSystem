from functools import wraps

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from school.forms import AccountForm, StudentLinkForm
from school.models import (
    AdminProfile,
    Student,
    Teacher,
    Guardian,
    StudentGuardian,
    Attendance,
    ClassPlacement,
    SchoolClass,
)

User = get_user_model()


ROLES = {
    "students": {
        "model": Student,
        "number_field": "student_number",
        "singular": "Student",
        "plural": "Students",
    },
    "teachers": {
        "model": Teacher,
        "number_field": "teacher_number",
        "singular": "Teacher",
        "plural": "Teachers",
    },
    "guardians": {
        "model": Guardian,
        "number_field": "guardian_number",
        "singular": "Guardian",
        "plural": "Guardians",
    },
    "administrators": {
        "model": AdminProfile,
        "number_field": "admin_number",
        "singular": "Administrator",
        "plural": "Administrators",
    },
}


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not AdminProfile.objects.filter(user=request.user).exists():
            return HttpResponseForbidden(
                "Administrator access required."
            )
        return view(request, *args, **kwargs)

    return wrapper


def get_role(role):
    return ROLES.get(role)


@admin_required
def role_list(request, role):
    config = get_role(role)

    if not config:
        return HttpResponseForbidden("Invalid account category.")

    model = config["model"]
    number_field = config["number_field"]

    accounts = model.objects.select_related("user").order_by(number_field)

    if role == "guardians":
        accounts = accounts.prefetch_related(
            "studentguardian_set__student__user"
        )

    search = request.GET.get("search", "").strip()
    status = request.GET.get("status", "all")

    if search:
        accounts = accounts.filter(
            Q(**{f"{number_field}__icontains": search})
            | Q(user__first_name__icontains=search)
            | Q(user__last_name__icontains=search)
            | Q(user__email__icontains=search)
        )

    if status == "active":
        accounts = accounts.filter(user__is_active=True)
    elif status == "inactive":
        accounts = accounts.filter(user__is_active=False)

    page_obj = Paginator(accounts, 10).get_page(
        request.GET.get("page")
    )

    return render(request, "school/accounts/list.html", {
        "page_obj": page_obj,
        "role": role,
        "config": config,
        "search": search,
        "status": status,
    })


@admin_required
def account_create(request, role):
    config = get_role(role)

    if not config:
        return HttpResponseForbidden("Invalid account category.")

    form = AccountForm(
        request.POST or None,
        editing=False,
    )

    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data

        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    email=data["email"],
                    password=data["password"],
                    first_name=data["first_name"],
                    last_name=data["last_name"],
                    gender=data["gender"],
                    is_active=True,
                    is_staff=False,
                )

                config["model"].objects.create(
                    user=user,
                    **{
                        config["number_field"]: data["role_number"]
                    },
                )

            messages.success(
                request,
                f'{config["singular"]} created successfully.',
            )
            return redirect("role_list", role=role)

        except Exception:
            messages.error(
                request,
                "The account could not be created. "
                "Check the identification number and database constraints.",
            )

    return render(request, "school/accounts/form.html", {
        "form": form,
        "role": role,
        "config": config,
        "editing": False,
    })


@admin_required
def account_detail(request, role, number):
    config = get_role(role)

    if not config:
        return HttpResponseForbidden("Invalid account category.")

    account = get_object_or_404(
        config["model"].objects.select_related("user"),
        **{config["number_field"]: number},
    )

    context = {
        "account": account,
        "role": role,
        "config": config,
        "number": number,
    }

    if role == "students":
        context["guardian_links"] = (
            StudentGuardian.objects
            .filter(student=account)
            .select_related("guardian__user")
        )

    elif role == "guardians":
        context["student_links"] = (
            StudentGuardian.objects
            .filter(guardian=account)
            .select_related("student__user")
            .order_by("student__user__last_name", "student__user__first_name")
        )
        context["student_link_form"] = StudentLinkForm(guardian=account)

    return render(request, "school/accounts/detail.html", context)


@admin_required
def account_edit(request, role, number):
    config = get_role(role)

    if not config:
        return HttpResponseForbidden("Invalid account category.")

    account = get_object_or_404(
        config["model"].objects.select_related("user"),
        **{config["number_field"]: number},
    )

    user = account.user

    initial = {
        "role_number": number,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "email": user.email,
        "gender": user.gender,
    }

    form = AccountForm(
        request.POST or None,
        initial=initial,
        user=user,
        editing=True,
    )

    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data

        try:
            with transaction.atomic():
                user.first_name = data["first_name"]
                user.last_name = data["last_name"]
                user.email = data["email"]
                user.gender = data["gender"]

                if data["password"]:
                    user.set_password(data["password"])

                user.save()

            messages.success(
                request,
                f'{config["singular"]} updated successfully.',
            )
            return redirect(
                "account_detail",
                role=role,
                number=number,
            )

        except Exception:
            messages.error(
                request,
                "The account could not be updated.",
            )

    return render(request, "school/accounts/form.html", {
        "form": form,
        "role": role,
        "config": config,
        "editing": True,
    })


@admin_required
@require_POST
def account_toggle_active(request, role, number):
    config = get_role(role)

    if not config:
        return HttpResponseForbidden("Invalid account category.")

    account = get_object_or_404(
        config["model"].objects.select_related("user"),
        **{config["number_field"]: number},
    )

    if account.user_id == request.user.pk:
        messages.error(request, "You cannot deactivate your own account.")
        return redirect(
            "account_detail",
            role=role,
            number=number,
        )

    account.user.is_active = not account.user.is_active
    account.user.save(update_fields=["is_active"])

    state = "activated" if account.user.is_active else "deactivated"

    messages.success(
        request,
        f'{config["singular"]} account {state}.',
    )

    return redirect(
        "account_detail",
        role=role,
        number=number,
    )


# Preserve the existing student URLs.

def student_list(request):
    return role_list(request, "students")


def student_create(request):
    return account_create(request, "students")


from school.forms import GuardianLinkForm
from school.models import StudentGuardian


@admin_required
def student_guardians(request, number):
    student = get_object_or_404(
        Student.objects.select_related("user"),
        student_number=number,
    )

    form = GuardianLinkForm(
        request.POST or None,
        student=student,
    )

    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data

        try:
            with transaction.atomic():
                if data["is_primary"]:
                    StudentGuardian.objects.filter(
                        student=student,
                    ).update(is_primary=False)

                StudentGuardian.objects.create(
                    student=student,
                    guardian=data["guardian"],
                    relationship_type=data["relationship_type"],
                    is_primary=data["is_primary"],
                )

            messages.success(
                request,
                "Guardian linked to student successfully.",
            )
            return redirect(
                "student_guardians",
                number=number,
            )

        except Exception:
            messages.error(
                request,
                "Unable to link guardian. Please check the relationship.",
            )

    links = (
        StudentGuardian.objects
        .filter(student=student)
        .select_related("guardian__user")
        .order_by("-is_primary", "guardian__user__last_name")
    )

    return render(request, "school/accounts/student_guardians.html", {
        "student": student,
        "links": links,
        "form": form,
    })


@admin_required
@require_POST
def student_guardian_remove(request, number, guardian_number):
    student = get_object_or_404(
        Student,
        student_number=number,
    )

    link = get_object_or_404(
        StudentGuardian,
        student=student,
        guardian__guardian_number=guardian_number,
    )

    link.delete()

    messages.success(
        request,
        "Guardian relationship removed. The guardian account remains intact.",
    )

    return redirect(
        "student_guardians",
        number=number,
    )


@admin_required
@require_POST
def guardian_student_add(request, number):
    guardian = get_object_or_404(
        Guardian.objects.select_related("user"),
        guardian_number=number,
    )

    form = StudentLinkForm(request.POST, guardian=guardian)

    if form.is_valid():
        data = form.cleaned_data
        student = data["student"]

        try:
            with transaction.atomic():
                if data["is_primary"]:
                    StudentGuardian.objects.filter(
                        student=student,
                    ).update(is_primary=False)

                StudentGuardian.objects.create(
                    student=student,
                    guardian=guardian,
                    relationship_type=data["relationship_type"],
                    is_primary=data["is_primary"],
                )

            messages.success(
                request,
                f'{student.user.get_full_name()} was linked to this guardian.',
            )
        except Exception:
            messages.error(
                request,
                "Unable to link the student. Please check the relationship.",
            )
    else:
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)

    return redirect(
        "account_detail",
        role="guardians",
        number=number,
    )


# ==========================================================
# ACADEMIC MANAGEMENT
# ==========================================================

from school.forms import AcademicYearForm, SubjectForm, SchoolClassForm
from school.models import AcademicYear, Subject, SchoolClass


ACADEMIC_MODULES = {
    "years": {
        "title": "Academic Years",
        "model": AcademicYear,
        "form": AcademicYearForm,
        "fields": ["academic_year_id", "year_name", "date_start", "date_end"],
        "identifier": "academic_year_id",
    },
    "subjects": {
        "title": "Subjects",
        "model": Subject,
        "form": SubjectForm,
        "fields": ["subject_id", "subject_name"],
        "identifier": "subject_id",
    },
    "classes": {
        "title": "Classes",
        "model": SchoolClass,
        "form": SchoolClassForm,
        "fields": ["class_id", "class_name", "academic_year", "grade_level",
                   "homeroom_teacher"],
        "identifier": "class_id",
    },
}


@admin_required
def academic_list(request, module):
    config = ACADEMIC_MODULES.get(module)
    if not config:
        return HttpResponseForbidden("Invalid academic category.")

    objects = config["model"].objects.all()

    if module == "years":
        objects = objects.order_by("-date_start")
    elif module == "subjects":
        objects = objects.order_by("subject_name")
    else:
        objects = objects.select_related(
            "academic_year", "homeroom_teacher__user"
        ).order_by("academic_year__date_start", "class_name")

    rows = []
    for obj in objects:
        if module == "years":
            values = [
                obj.academic_year_id, obj.year_name or "—",
                obj.date_start, obj.date_end,
            ]
        elif module == "subjects":
            values = [obj.subject_id, obj.subject_name]
        else:
            values = [
                obj.class_id, obj.class_name or "Unnamed",
                str(obj.academic_year),
                obj.grade_level or "—",
                str(obj.homeroom_teacher),
            ]

        rows.append({
            "values": values,
            "identifier": getattr(obj, config["identifier"]),
        })

    return render(request, "school/academics/list.html", {
        "config": config,
        "module": module,
        "rows": rows,
    })


@admin_required
def academic_create(request, module):
    config = ACADEMIC_MODULES.get(module)
    if not config:
        return HttpResponseForbidden("Invalid academic category.")

    form = config["form"](request.POST or None)

    if request.method == "POST" and form.is_valid():
        try:
            form.save()
            messages.success(request, f"{config['title']} record created.")
            return redirect("academic_list", module=module)
        except Exception:
            messages.error(
                request,
                "Could not save this record. Check for duplicate IDs or conflicting records.",
            )

    return render(request, "school/academics/form.html", {
        "form": form,
        "config": config,
        "module": module,
        "editing": False,
    })


@admin_required
def academic_edit(request, module, identifier):
    config = ACADEMIC_MODULES.get(module)
    if not config:
        return HttpResponseForbidden("Invalid academic category.")

    obj = get_object_or_404(
        config["model"],
        **{config["identifier"]: identifier},
    )

    form = config["form"](request.POST or None, instance=obj)

    if request.method == "POST" and form.is_valid():
        try:
            form.save()
            messages.success(request, f"{config['title']} record updated.")
            return redirect("academic_list", module=module)
        except Exception:
            messages.error(request, "Could not update this record.")

    return render(request, "school/academics/form.html", {
        "form": form,
        "config": config,
        "module": module,
        "editing": True,
    })


# ==========================================================
# CLASS PLACEMENTS AND TEACHING ASSIGNMENTS
# ==========================================================

from school.forms import ClassPlacementForm, TeachingForm
from school.models import ClassPlacement, Teaching


@admin_required
def placement_list(request):
    placements = ClassPlacement.objects.select_related(
        "student__user",
        "school_class__academic_year",
    ).order_by("-date_assigned")

    search = request.GET.get("search", "").strip()
    status = request.GET.get("status", "")

    if search:
        placements = placements.filter(
            Q(student__user__first_name__icontains=search)
            | Q(student__user__last_name__icontains=search)
            | Q(student__student_number__icontains=search)
            | Q(school_class__class_name__icontains=search)
        )

    if status in dict(ClassPlacement.Status.choices):
        placements = placements.filter(status=status)

    return render(request, "school/placements/list.html", {
        "placements": placements,
        "search": search,
        "status": status,
        "statuses": ClassPlacement.Status.choices,
    })


@admin_required
def placement_create(request):
    form = ClassPlacementForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        try:
            form.save()
            messages.success(request, "Student placement created successfully.")
            return redirect("placement_list")
        except Exception:
            messages.error(
                request,
                "Could not create placement. This student may already be assigned to this class.",
            )

    return render(request, "school/placements/form.html", {
        "form": form,
        "editing": False,
    })


@admin_required
def placement_edit(request, placement_id):
    placement = get_object_or_404(
        ClassPlacement,
        class_placement_id=placement_id,
    )
    form = ClassPlacementForm(request.POST or None, instance=placement)

    if request.method == "POST" and form.is_valid():
        try:
            form.save()
            messages.success(request, "Student placement updated successfully.")
            return redirect("placement_list")
        except Exception:
            messages.error(request, "Could not update this placement.")

    return render(request, "school/placements/form.html", {
        "form": form,
        "editing": True,
    })


@admin_required
def teaching_list(request):
    assignments = Teaching.objects.select_related(
        "teacher__user",
        "school_class__academic_year",
        "subject",
    ).order_by("school_class__class_name", "subject__subject_name")

    search = request.GET.get("search", "").strip()

    if search:
        assignments = assignments.filter(
            Q(teacher__user__first_name__icontains=search)
            | Q(teacher__user__last_name__icontains=search)
            | Q(school_class__class_name__icontains=search)
            | Q(subject__subject_name__icontains=search)
        )

    return render(request, "school/teaching/list.html", {
        "assignments": assignments,
        "search": search,
    })


@admin_required
def teaching_create(request):
    form = TeachingForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        try:
            form.save()
            messages.success(request, "Teaching assignment created successfully.")
            return redirect("teaching_list")
        except Exception:
            messages.error(
                request,
                "Could not create assignment. This class may already have a teacher assigned to that subject.",
            )

    return render(request, "school/teaching/form.html", {
        "form": form,
        "editing": False,
    })


@admin_required
def teaching_edit(request, teaching_id):
    assignment = get_object_or_404(
        Teaching,
        teaching_id=teaching_id,
    )
    form = TeachingForm(request.POST or None, instance=assignment)

    if request.method == "POST" and form.is_valid():
        try:
            form.save()
            messages.success(request, "Teaching assignment updated successfully.")
            return redirect("teaching_list")
        except Exception:
            messages.error(request, "Could not update this assignment.")

    return render(request, "school/teaching/form.html", {
        "form": form,
        "editing": True,
    })

# ATTENDANCE MANAGEMENT

from school.models import Attendance, SchoolClass
from django.utils.dateparse import parse_date
from django.utils import timezone


@admin_required
def attendance_list(request):
    classes = SchoolClass.objects.select_related(
        "academic_year"
    ).order_by("-academic_year__date_start", "class_name")

    class_id = request.POST.get("class_id") if request.method == "POST" else request.GET.get("class_id", "")
    date_value = request.POST.get("date_attended") if request.method == "POST" else request.GET.get("date", str(timezone.localdate()))

    selected_date = parse_date(date_value) if date_value else None
    selected_class = None
    placements = []
    errors = []

    if not selected_date:
        errors.append("Please select a valid attendance date.")

    if class_id:
        selected_class = get_object_or_404(SchoolClass, pk=class_id)

        placements = list(
            ClassPlacement.objects.select_related(
                "student__user"
            ).filter(
                school_class=selected_class,
                status=ClassPlacement.Status.ACTIVE,
            ).order_by(
                "student__user__last_name",
                "student__user__first_name",
            )
        )

    existing = {}
    if selected_class and selected_date:
        existing = {
            record.class_placement_id: record
            for record in Attendance.objects.filter(
                class_placement__in=placements,
                date_attended=selected_date,
            )
        }

    for placement in placements:
        record = existing.get(placement.class_placement_id)
        placement.attendance_status = record.status if record else "Present"

    if request.method == "POST" and selected_class and selected_date:
        submitted_statuses = {}

        for placement in placements:
            status = request.POST.get(
                f"status_{placement.class_placement_id}", ""
            )

            if status not in dict(Attendance.Status.choices):
                errors.append(
                    f"Please select a valid status for {placement.student}."
                )
            else:
                submitted_statuses[placement.class_placement_id] = status

        if not errors:
            try:
                with transaction.atomic():
                    for placement in placements:
                        Attendance.objects.update_or_create(
                            class_placement=placement,
                            date_attended=selected_date,
                            defaults={
                                "status": submitted_statuses[
                                    placement.class_placement_id
                                ]
                            },
                        )

                messages.success(
                    request,
                    f"Attendance saved for {len(placements)} students."
                )
                return redirect(
                    f"/attendance/?class_id={selected_class.pk}&date={selected_date}"
                )

            except Exception:
                errors.append(
                    "Attendance could not be saved. Please check the server logs."
                )

    roster = [
        {
            "placement": placement,
            "attendance": existing.get(placement.class_placement_id),
        }
        for placement in placements
    ]

    return render(request, "school/attendance/list.html", {
        "classes": classes,
        "selected_class": selected_class,
        "selected_date": date_value,
        "roster": roster,
        "statuses": Attendance.Status.choices,
        "errors": errors,
    })


@admin_required
def attendance_list(request):
    selected_class = request.GET.get("class", "").strip()
    selected_date = request.GET.get(
        "date", timezone.localdate().isoformat()
    )
    search = request.GET.get("search", "").strip()

    records = Attendance.objects.select_related(
        "class_placement__student__user",
        "class_placement__school_class",
    ).order_by("-date_attended", "class_placement__student__user__last_name")

    if selected_class:
        records = records.filter(
            class_placement__school_class_id=selected_class
        )

    if selected_date:
        records = records.filter(date_attended=selected_date)

    if search:
        records = records.filter(
            Q(class_placement__student__user__first_name__icontains=search)
            | Q(class_placement__student__user__last_name__icontains=search)
            | Q(class_placement__student__student_number__icontains=search)
        )

    return render(request, "school/attendance/list.html", {
        "records": records,
        "classes": SchoolClass.objects.select_related(
            "academic_year"
        ).order_by("-academic_year__date_start", "class_name"),
        "selected_class": selected_class,
        "selected_date": selected_date,
        "search": search,
    })


@admin_required
def attendance_bulk(request):
    classes = SchoolClass.objects.select_related(
        "academic_year"
    ).order_by("-academic_year__date_start", "class_name")

    selected_class = request.GET.get(
        "class", request.POST.get("school_class", "")
    )
    selected_date = request.GET.get(
        "date",
        request.POST.get("date_attended", timezone.localdate().isoformat())
    )

    if request.method == "POST":
        selected_class = request.POST.get("school_class", "")
        selected_date = request.POST.get("date_attended", "")

        if not selected_class or not selected_date:
            messages.error(request, "Please select a class and date.")
            return redirect("attendance_bulk")

    placements = ClassPlacement.objects.filter(
        school_class_id=selected_class,
        status=ClassPlacement.Status.ACTIVE,
    ).select_related("student__user").order_by(
        "student__user__last_name",
        "student__user__first_name",
    ) if selected_class else ClassPlacement.objects.none()

    existing = {}
    if selected_class and selected_date:
        existing = {
            record.class_placement_id: record
            for record in Attendance.objects.filter(
                class_placement__in=placements,
                date_attended=selected_date,
            )
        }

    if request.method == "POST":
        if not placements.exists():
            messages.error(request, "There are no active students in this class.")
            return redirect("attendance_bulk")

        valid_statuses = dict(Attendance.Status.choices)
        submitted = {}

        for placement in placements:
            status = request.POST.get(f"status_{placement.class_placement_id}")
            if status not in valid_statuses:
                messages.error(
                    request,
                    "Please select a valid attendance status for every student.",
                )
                return redirect(
                    f"/attendance/bulk/?class={selected_class}&date={selected_date}"
                )
            submitted[placement.class_placement_id] = status

        try:
            with transaction.atomic():
                for placement in placements:
                    Attendance.objects.update_or_create(
                        class_placement=placement,
                        date_attended=selected_date,
                        defaults={
                            "status": submitted[placement.class_placement_id]
                        },
                    )
            messages.success(
                request,
                f"Attendance saved for {len(submitted)} students.",
            )
            return redirect(
                f"/attendance/?class={selected_class}&date={selected_date}"
            )
        except Exception:
            messages.error(
                request,
                "Attendance could not be saved. Please check the records and try again.",
            )

    return render(request, "school/attendance/bulk.html", {
        "classes": classes,
        "placements": placements,
        "existing": existing,
        "selected_class": str(selected_class),
        "selected_date": selected_date,
        "statuses": Attendance.Status.choices,
    })


from school.forms import AssessmentForm, GradeForm
from school.models import Assessment, Submission, Grade


@admin_required
def assessment_list(request):
    assessments = Assessment.objects.select_related(
        "teaching__school_class__academic_year",
        "teaching__subject",
        "teaching__teacher__user",
    ).order_by("-date_due", "title")

    search = request.GET.get("search", "").strip()

    if search:
        assessments = assessments.filter(
            Q(title__icontains=search)
            | Q(teaching__subject__subject_name__icontains=search)
            | Q(teaching__school_class__class_name__icontains=search)
            | Q(teaching__teacher__user__first_name__icontains=search)
            | Q(teaching__teacher__user__last_name__icontains=search)
        )

    return render(request, "school/assessments/list.html", {
        "assessments": assessments,
        "search": search,
    })


@admin_required
def assessment_create(request):
    form = AssessmentForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        try:
            assessment = form.save()
            messages.success(request, "Assessment created successfully.")
            return redirect("submission_list", assessment_id=assessment.assessment_id)
        except Exception:
            messages.error(request, "Could not create the assessment.")

    return render(request, "school/assessments/form.html", {
        "form": form,
        "editing": False,
    })


@admin_required
def assessment_edit(request, assessment_id):
    assessment = get_object_or_404(
        Assessment,
        assessment_id=assessment_id,
    )
    form = AssessmentForm(request.POST or None, instance=assessment)

    if request.method == "POST" and form.is_valid():
        try:
            form.save()
            messages.success(request, "Assessment updated successfully.")
            return redirect("submission_list", assessment_id=assessment_id)
        except Exception:
            messages.error(request, "Could not update the assessment.")

    return render(request, "school/assessments/form.html", {
        "form": form,
        "editing": True,
    })


@admin_required
def submission_list(request, assessment_id):
    assessment = get_object_or_404(
        Assessment.objects.select_related(
            "teaching__school_class",
            "teaching__subject",
            "teaching__teacher__user",
        ),
        assessment_id=assessment_id,
    )

    if request.method == "POST":
        school_class = assessment.teaching.school_class

        placements = ClassPlacement.objects.filter(
            school_class=school_class,
            status=ClassPlacement.Status.ACTIVE,
        )

        new_submissions = [
            Submission(
                assessment=assessment,
                class_placement=placement,
                status=Submission.Status.UNGRADED,
                file_path="",
            )
            for placement in placements
        ]

        try:
            with transaction.atomic():
                Submission.objects.bulk_create(
                    new_submissions,
                    ignore_conflicts=True,
                )

            messages.success(
                request,
                "Submission records generated for the active students.",
            )
        except Exception:
            messages.error(request, "Could not generate submission records.")

        return redirect("submission_list", assessment_id=assessment_id)

    submissions = Submission.objects.filter(
        assessment=assessment
    ).select_related(
        "class_placement__student__user",
        "grade",
    ).order_by(
        "class_placement__student__user__last_name",
        "class_placement__student__user__first_name",
    )

    return render(request, "school/assessments/submissions.html", {
        "assessment": assessment,
        "submissions": submissions,
    })


@admin_required
def grade_edit(request, submission_id):
    submission = get_object_or_404(
        Submission.objects.select_related(
            "assessment",
            "class_placement__student__user",
        ),
        submission_id=submission_id,
    )

    grade, created = Grade.objects.get_or_create(
        submission=submission,
    )

    form = GradeForm(
        request.POST or None,
        instance=grade,
        submission=submission,
    )

    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                saved_grade = form.save(commit=False)
                saved_grade.submission = submission

                if saved_grade.score is not None and not saved_grade.date_graded:
                    saved_grade.date_graded = timezone.localdate()

                saved_grade.save()

                submission.status = (
                    Submission.Status.GRADED
                    if saved_grade.score is not None
                    else Submission.Status.UNGRADED
                )
                submission.save(update_fields=["status"])

            messages.success(request, "Grade saved successfully.")
            return redirect(
                "submission_list",
                assessment_id=submission.assessment.assessment_id,
            )
        except Exception:
            messages.error(request, "Could not save this grade.")

    return render(request, "school/assessments/grade_form.html", {
        "form": form,
        "submission": submission,
    })


# Tuition and payment management
from decimal import Decimal
from django.db.models import Sum, Value, DecimalField
from django.db.models.functions import Coalesce
from school.forms import TuitionGenerationForm, PaymentForm
from school.models import Tuition, Payment, Guardian, StudentGuardian


@admin_required
def tuition_list(request):
    period = request.GET.get("period", "").strip()
    status = request.GET.get("status", "").strip()
    search = request.GET.get("search", "").strip()

    tuition_records = Tuition.objects.select_related(
        "class_placement__student__user",
        "class_placement__school_class",
    ).annotate(
        total_paid=Coalesce(
            Sum("payment__amount_paid"),
            Value(Decimal("0.00")),
            output_field=DecimalField(max_digits=12, decimal_places=2),
        )
    ).order_by("-billing_period", "class_placement__student__user__last_name")

    if period:
        tuition_records = tuition_records.filter(billing_period=period)

    if status:
        tuition_records = tuition_records.filter(status=status)

    if search:
        tuition_records = tuition_records.filter(
            Q(class_placement__student__user__first_name__icontains=search)
            | Q(class_placement__student__user__last_name__icontains=search)
            | Q(class_placement__student__student_number__icontains=search)
        )

    for record in tuition_records:
        record.balance = record.amount_due - record.total_paid

    periods = Tuition.objects.order_by(
        "-billing_period"
    ).values_list("billing_period", flat=True).distinct()

    return render(request, "school/tuition/list.html", {
        "tuition_records": tuition_records,
        "periods": periods,
        "selected_period": period,
        "selected_status": status,
        "search": search,
        "statuses": Tuition.Status.choices,
    })


@admin_required
def tuition_generate(request):
    form = TuitionGenerationForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        billing_period = form.cleaned_data["billing_period"]
        amount_due = form.cleaned_data["amount_due"]
        date_due = form.cleaned_data["date_due"]

        placements = ClassPlacement.objects.filter(
            status=ClassPlacement.Status.ACTIVE
        )

        created_count = 0
        skipped_count = 0

        try:
            with transaction.atomic():
                for placement in placements.iterator():
                    _, created = Tuition.objects.get_or_create(
                        class_placement=placement,
                        billing_period=billing_period,
                        defaults={
                            "amount_due": amount_due,
                            "date_due": date_due,
                            "status": Tuition.Status.UNPAID,
                        },
                    )

                    if created:
                        created_count += 1
                    else:
                        skipped_count += 1

            messages.success(
                request,
                f"Generated {created_count} tuition records. "
                f"Skipped {skipped_count} existing records."
            )
            return redirect("tuition_list")

        except Exception:
            messages.error(request, "Could not generate tuition records.")

    return render(request, "school/tuition/generate.html", {
        "form": form,
    })


@admin_required
def payment_create(request, tuition_id):
    tuition = get_object_or_404(
        Tuition.objects.select_related(
            "class_placement__student__user"
        ),
        tuition_id=tuition_id,
    )

    total_paid = Payment.objects.filter(
        tuition=tuition
    ).aggregate(
        total=Sum("amount_paid")
    )["total"] or Decimal("0.00")

    outstanding = tuition.amount_due - total_paid

    if outstanding <= 0:
        messages.info(request, "This tuition has already been fully paid.")
        return redirect("tuition_list")

    form = PaymentForm(
        request.POST or None,
        tuition=tuition,
        outstanding=outstanding,
    )

    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                payment = form.save(commit=False)
                payment.tuition = tuition
                payment.save()

                new_total = Payment.objects.filter(
                    tuition=tuition
                ).aggregate(
                    total=Sum("amount_paid")
                )["total"] or Decimal("0.00")

                tuition.status = (
                    Tuition.Status.PAID
                    if new_total >= tuition.amount_due
                    else Tuition.Status.PARTIAL
                )
                tuition.save(update_fields=["status"])

            messages.success(request, "Payment recorded successfully.")
            return redirect("tuition_list")

        except Exception:
            messages.error(request, "Could not record the payment.")

    return render(request, "school/tuition/payment_form.html", {
        "form": form,
        "tuition": tuition,
        "outstanding": outstanding,
    })


@admin_required
def payment_list(request):
    search = request.GET.get("search", "").strip()

    payments = Payment.objects.select_related(
        "guardian__user",
        "tuition__class_placement__student__user",
    ).order_by("-date_paid", "-payment_id")

    if search:
        payments = payments.filter(
            Q(guardian__user__first_name__icontains=search)
            | Q(guardian__user__last_name__icontains=search)
            | Q(guardian__guardian_number__icontains=search)
            | Q(tuition__class_placement__student__user__first_name__icontains=search)
            | Q(tuition__class_placement__student__user__last_name__icontains=search)
            | Q(tuition__class_placement__student__student_number__icontains=search)
        )

    return render(request, "school/tuition/payments.html", {
        "payments": payments,
        "search": search,
    })


# TEACHER FUNCTIONALITY

from django.utils.dateparse import parse_date
from school.models import Teaching, Assessment, Submission, Grade
from school.forms import AssessmentForm, GradeForm


def get_assigned_teacher(request):
    return get_object_or_404(Teacher, user=request.user)


@login_required
def teacher_attendance(request):
    teacher = get_assigned_teacher(request)

    assignments = Teaching.objects.filter(
        teacher=teacher
    ).select_related("school_class", "school_class__academic_year")

    classes = SchoolClass.objects.filter(
        teaching__in=assignments
    ).distinct().select_related("academic_year").order_by("class_name")

    selected_class = request.POST.get(
        "school_class", request.GET.get("class", "")
    )
    selected_date = request.POST.get(
        "date_attended",
        request.GET.get("date", timezone.localdate().isoformat()),
    )

    school_class = None
    placements = []
    existing = {}
    errors = []

    if selected_class:
        school_class = get_object_or_404(
            SchoolClass,
            pk=selected_class,
            teaching__teacher=teacher,
        )

        placements = list(
            ClassPlacement.objects.filter(
                school_class=school_class,
                status=ClassPlacement.Status.ACTIVE,
            ).select_related("student__user").order_by(
                "student__user__last_name",
                "student__user__first_name",
            )
        )

    attendance_date = parse_date(selected_date) if selected_date else None

    if selected_class and not attendance_date:
        errors.append("Please select a valid attendance date.")

    if school_class and attendance_date:
        existing = {
            record.class_placement_id: record
            for record in Attendance.objects.filter(
                class_placement__in=placements,
                date_attended=attendance_date,
            )
        }

    for placement in placements:
        record = existing.get(placement.class_placement_id)
        placement.attendance_status = record.status if record else "Present"

    if request.method == "POST" and school_class and attendance_date:
        submitted = {}
        valid_statuses = dict(Attendance.Status.choices)

        for placement in placements:
            status = request.POST.get(
                f"status_{placement.class_placement_id}", ""
            )
            if status not in valid_statuses:
                errors.append(
                    f"Invalid attendance status for {placement.student}."
                )
            else:
                submitted[placement.class_placement_id] = status

        if not errors:
            try:
                with transaction.atomic():
                    for placement in placements:
                        Attendance.objects.update_or_create(
                            class_placement=placement,
                            date_attended=attendance_date,
                            defaults={
                                "status": submitted[placement.class_placement_id]
                            },
                        )

                messages.success(request, "Attendance saved successfully.")
                return redirect(
                    f"/portal/teacher/attendance/?class={school_class.pk}&date={attendance_date}"
                )
            except Exception:
                errors.append("Could not save attendance. Please try again.")

    return render(request, "portals/teacher_attendance.html", {
        "teacher": teacher,
        "classes": classes,
        "selected_class": str(selected_class),
        "selected_date": selected_date,
        "school_class": school_class,
        "placements": placements,
        "statuses": Attendance.Status.choices,
        "errors": errors,
    })


@login_required
def teacher_assessment_create(request):
    teacher = get_assigned_teacher(request)

    form = AssessmentForm(request.POST or None)
    form.fields["teaching"].queryset = Teaching.objects.filter(
        teacher=teacher
    ).select_related(
        "school_class", "school_class__academic_year", "subject"
    ).order_by("school_class__class_name", "subject__subject_name")

    if request.method == "POST" and form.is_valid():
        try:
            assessment = form.save()
            messages.success(request, "Assessment created successfully.")
            return redirect(
                "teacher_submission_list",
                assessment_id=assessment.assessment_id,
            )
        except Exception:
            messages.error(request, "Could not create the assessment.")

    return render(request, "portals/teacher_assessment_form.html", {
        "form": form,
    })


@login_required
def teacher_submission_list(request, assessment_id):
    teacher = get_assigned_teacher(request)

    assessment = get_object_or_404(
        Assessment.objects.select_related(
            "teaching__teacher",
            "teaching__school_class",
            "teaching__subject",
        ),
        assessment_id=assessment_id,
        teaching__teacher=teacher,
    )

    if request.method == "POST":
        placements = ClassPlacement.objects.filter(
            school_class=assessment.teaching.school_class,
            status=ClassPlacement.Status.ACTIVE,
        )

        new_submissions = [
            Submission(
                assessment=assessment,
                class_placement=placement,
                status=Submission.Status.UNGRADED,
                file_path="",
            )
            for placement in placements
        ]

        try:
            with transaction.atomic():
                Submission.objects.bulk_create(
                    new_submissions,
                    ignore_conflicts=True,
                )
            messages.success(
                request,
                "Submission records generated for active students.",
            )
        except Exception:
            messages.error(request, "Could not generate submission records.")

        return redirect(
            "teacher_submission_list",
            assessment_id=assessment_id,
        )

    submissions = Submission.objects.filter(
        assessment=assessment
    ).select_related(
        "class_placement__student__user",
        "grade",
    ).order_by(
        "class_placement__student__user__last_name",
        "class_placement__student__user__first_name",
    )

    return render(request, "portals/teacher_submissions.html", {
        "assessment": assessment,
        "submissions": submissions,
    })


@login_required
def teacher_grade_edit(request, submission_id):
    teacher = get_assigned_teacher(request)

    submission = get_object_or_404(
        Submission.objects.select_related(
            "assessment__teaching__teacher",
            "class_placement__student__user",
        ),
        submission_id=submission_id,
        assessment__teaching__teacher=teacher,
    )

    grade, created = Grade.objects.get_or_create(
        submission=submission,
    )

    form = GradeForm(
        request.POST or None,
        instance=grade,
        submission=submission,
    )

    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                saved_grade = form.save(commit=False)
                saved_grade.submission = submission

                if saved_grade.score is not None and not saved_grade.date_graded:
                    saved_grade.date_graded = timezone.localdate()

                saved_grade.save()

                submission.status = (
                    Submission.Status.GRADED
                    if saved_grade.score is not None
                    else Submission.Status.UNGRADED
                )
                submission.save(update_fields=["status"])

            messages.success(request, "Grade saved successfully.")
            return redirect(
                "teacher_submission_list",
                assessment_id=submission.assessment.assessment_id,
            )
        except Exception:
            messages.error(request, "Could not save this grade.")

    return render(request, "portals/teacher_grade_form.html", {
        "form": form,
        "submission": submission,
    })


@login_required
def guardian_tuition_payment(request, tuition_id):
    guardian = get_object_or_404(
        Guardian,
        user=request.user,
    )

    # Only allow payment for tuition belonging to a linked child.
    tuition = get_object_or_404(
        Tuition.objects.select_related(
            "class_placement__student__user"
        ).filter(
            class_placement__student__studentguardian__guardian=guardian
        ),
        tuition_id=tuition_id,
    )

    total_paid = Payment.objects.filter(
        tuition=tuition
    ).aggregate(
        total=Sum("amount_paid")
    )["total"] or Decimal("0.00")

    outstanding = max(
        Decimal("0.00"),
        tuition.amount_due - total_paid,
    )

    if outstanding <= 0:
        messages.info(request, "This tuition has already been fully paid.")
        return redirect("guardian_portal")

    from school.forms import GuardianPaymentForm

    form = GuardianPaymentForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        amount = form.cleaned_data["amount_paid"]

        if amount > outstanding:
            form.add_error(
                "amount_paid",
                f"Payment cannot exceed the outstanding balance of {outstanding:.2f}.",
            )
        else:
            try:
                with transaction.atomic():
                    payment = Payment(
                        tuition=tuition,
                        guardian=guardian,
                        amount_paid=amount,
                        method=form.cleaned_data["method"],
                        date_paid=timezone.localdate(),
                    )
                    payment.save()

                    new_total = Payment.objects.filter(
                        tuition=tuition
                    ).aggregate(
                        total=Sum("amount_paid")
                    )["total"] or Decimal("0.00")

                    tuition.status = (
                        Tuition.Status.PAID
                        if new_total >= tuition.amount_due
                        else Tuition.Status.PARTIAL
                    )
                    tuition.save(update_fields=["status"])

                messages.success(
                    request,
                    f"Simulated payment of {amount:.2f} recorded successfully.",
                )
                return redirect("guardian_portal")

            except Exception:
                messages.error(
                    request,
                    "The payment could not be recorded. Please try again.",
                )

    return render(request, "portals/guardian_payment.html", {
        "guardian": guardian,
        "tuition": tuition,
        "total_paid": total_paid,
        "outstanding": outstanding,
        "form": form,
    })
