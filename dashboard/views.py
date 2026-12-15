from django.utils import timezone
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.db.models import Sum, Value, DecimalField, Count, Q
from django.db.models.functions import Coalesce
from django.http import HttpResponseForbidden
from django.shortcuts import render, redirect

from school.models import (
    AdminProfile, Student, Teacher, Guardian, StudentGuardian,
    SchoolClass, Subject, Attendance, Tuition, Payment,
    ClassPlacement, Teaching, Assessment, Submission, Grade,
)


@login_required
def role_home(request):
    user = request.user

    if AdminProfile.objects.filter(user=user).exists():
        return redirect("dashboard")
    if Student.objects.filter(user=user).exists():
        return redirect("student_portal")
    if Teacher.objects.filter(user=user).exists():
        return redirect("teacher_portal")
    if Guardian.objects.filter(user=user).exists():
        return redirect("guardian_portal")

    return HttpResponseForbidden("No school role is assigned to this account.")


@login_required
def dashboard(request):
    if not AdminProfile.objects.filter(user=request.user).exists():
        return HttpResponseForbidden("Administrator access required.")

    context = {
        'student_count': Student.objects.count(),
        'teacher_count': Teacher.objects.count(),
        'guardian_count': Guardian.objects.count(),
        'class_count': SchoolClass.objects.count(),
        'subject_count': Subject.objects.count(),
        'attendance_count': Attendance.objects.count(),
        'tuition_count': Tuition.objects.count(),
        'payment_count': Payment.objects.count(),
    }

    return render(request, 'dashboard/dashboard.html', context)


@login_required
def student_portal(request):
    try:
        student = Student.objects.select_related("user").get(user=request.user)
    except Student.DoesNotExist:
        return HttpResponseForbidden("Student access required.")

    placements = ClassPlacement.objects.filter(
        student=student
    ).select_related(
        "school_class", "school_class__academic_year"
    ).order_by("-date_assigned")

    attendance_queryset = Attendance.objects.filter(
        class_placement__student=student
    )

    attendance = attendance_queryset.select_related(
        "class_placement__school_class"
    ).order_by("-date_attended")[:10]

    attendance_summary = attendance_queryset.aggregate(
        total=Count("attendance_id"),
        present=Count("attendance_id", filter=Q(status="Present")),
        late=Count("attendance_id", filter=Q(status="Late")),
        absent=Count("attendance_id", filter=Q(status="Absent")),
        excused=Count("attendance_id", filter=Q(status="Excused")),
    )

    attendance_denominator = (
        attendance_summary["present"]
        + attendance_summary["late"]
        + attendance_summary["absent"]
    )

    attendance_summary["rate"] = (
        round(
            (attendance_summary["present"] + attendance_summary["late"])
            * 100 / attendance_denominator,
            1,
        )
        if attendance_denominator else None
    )

    submissions = list(
        Submission.objects.filter(
            class_placement__student=student
        ).select_related(
            "assessment", "assessment__teaching__subject",
            "assessment__teaching__school_class", "grade"
        ).order_by("-assessment__date_due")
    )

    today = timezone.localdate()
    upcoming_assessments = []
    overdue_assessments = []
    subject_stats = {}
    all_percentages = []

    graded_count = 0
    submitted_count = 0

    for submission in submissions:
        assessment = submission.assessment
        due_date = assessment.date_due
        has_file = bool((submission.file_path or "").strip())

        grade = getattr(submission, "grade", None)
        score = grade.score if grade else None
        max_score = assessment.max_score

        is_graded = score is not None
        percentage = None

        if is_graded:
            graded_count += 1

        if has_file:
            submitted_count += 1

        if score is not None and max_score is not None and max_score > 0:
            percentage = round((score / max_score) * 100, 1)
            all_percentages.append(percentage)

            subject = assessment.teaching.subject
            key = subject.subject_id

            if key not in subject_stats:
                subject_stats[key] = {
                    "subject": subject.subject_name,
                    "total": 0,
                    "count": 0,
                }

            subject_stats[key]["total"] += percentage
            subject_stats[key]["count"] += 1

        submission.is_submitted = has_file
        submission.is_graded = is_graded
        submission.score_percentage = percentage
        submission.is_upcoming = (
            not has_file and due_date is not None and due_date >= today
        )
        submission.is_overdue = (
            not has_file and due_date is not None and due_date < today
        )

        if submission.is_upcoming:
            upcoming_assessments.append(submission)

        if submission.is_overdue:
            overdue_assessments.append(submission)

    subject_performance = []

    for stats in subject_stats.values():
        subject_performance.append({
            "subject": stats["subject"],
            "graded_count": stats["count"],
            "average": round(stats["total"] / stats["count"], 1),
        })

    subject_performance.sort(key=lambda item: item["subject"].lower())

    overall_average = (
        round(sum(all_percentages) / len(all_percentages), 1)
        if all_percentages else None
    )

    academic_summary = {
        "overall_average": overall_average,
        "upcoming_count": len(upcoming_assessments),
        "overdue_count": len(overdue_assessments),
        "submitted_count": submitted_count,
        "graded_count": graded_count,
        "assessment_count": len(submissions),
    }

    tuition_records = Tuition.objects.filter(
        class_placement__student=student
    ).annotate(
        total_paid=Coalesce(
            Sum("payment__amount_paid"),
            Value(Decimal("0.00")),
            output_field=DecimalField(max_digits=12, decimal_places=2),
        )
    ).order_by("-billing_period")

    for record in tuition_records:
        record.balance = record.amount_due - record.total_paid

    # Build a summary for each child linked to this guardian.
    for child in children:
        attendance_stats = Attendance.objects.filter(
            class_placement__student=child
        ).aggregate(
            total=Count("pk"),
            attended=Count(
                "pk",
                filter=Q(status__in=["Present", "Late"]),
            ),
        )

        total_attendance = attendance_stats["total"] or 0
        attended = attendance_stats["attended"] or 0

        attendance_rate = (
            round(attended * 100 / total_attendance, 1)
            if total_attendance else None
        )

        graded_scores = Submission.objects.filter(
            class_placement__student=child,
            grade__score__isnull=False,
        ).values_list(
            "grade__score",
            "assessment__max_score",
        )

        percentages = [
            (Decimal(score) * Decimal("100")) / Decimal(max_score)
            for score, max_score in graded_scores
            if score is not None and max_score is not None and max_score > 0
        ]

        average_score = (
            round(sum(percentages) / len(percentages), 1)
            if percentages else None
        )

        outstanding = sum(
            (
                record.balance
                for record in tuition_records
                if record.class_placement.student_id == child.student_number
                and record.balance > 0
            ),
            Decimal("0.00"),
        )

        child.portal_summary = {
            "attendance_rate": attendance_rate,
            "attendance_total": total_attendance,
            "average_score": average_score,
            "graded_assessments": len(percentages),
            "outstanding_balance": outstanding,
        }

    payments = Payment.objects.filter(
        tuition__class_placement__student=student
    ).select_related(
        "tuition", "guardian"
    ).order_by("-date_paid", "-payment_id")

    return render(request, "portals/student.html", {
        "student": student,
        "placements": placements,
        "attendance": attendance,
        "attendance_summary": attendance_summary,
        "submissions": submissions,
        "academic_summary": academic_summary,
        "subject_performance": subject_performance,
        "upcoming_assessments": upcoming_assessments,
        "overdue_assessments": overdue_assessments,
        "tuition_records": tuition_records,
        "payments": payments,
    })


@login_required
def guardian_portal(request):
    try:
        guardian = Guardian.objects.select_related("user").get(user=request.user)
    except Guardian.DoesNotExist:
        return HttpResponseForbidden("Guardian access required.")

    children = Student.objects.filter(
        studentguardian__guardian=guardian
    ).select_related("user").distinct()

    # Build a summary for each child using only that child's records.
    for child in children:
        attendance_stats = Attendance.objects.filter(
            class_placement__student=child
        ).aggregate(
            total=Count("pk"),
            attended=Count(
                "pk",
                filter=Q(status__in=["Present", "Late"])
            ),
        )

        child.attendance_total = attendance_stats["total"]
        child.attendance_attended = attendance_stats["attended"]
        child.attendance_rate = (
            round(
                child.attendance_attended / child.attendance_total * 100,
                1,
            )
            if child.attendance_total else None
        )

        grades = Grade.objects.filter(
            submission__class_placement__student=child,
            score__isnull=False,
        ).select_related("submission__assessment")

        percentages = [
            grade.score / grade.submission.assessment.max_score * 100
            for grade in grades
            if grade.submission.assessment.max_score
        ]

        child.academic_average = (
            round(sum(percentages) / len(percentages), 1)
            if percentages else None
        )

        child.outstanding_balance = Decimal("0.00")

        child_tuition = Tuition.objects.filter(
            class_placement__student=child
        ).annotate(
            total_paid=Coalesce(
                Sum("payment__amount_paid"),
                Value(Decimal("0.00")),
                output_field=DecimalField(
                    max_digits=12,
                    decimal_places=2,
                ),
            )
        )

        for tuition in child_tuition:
            child.outstanding_balance += max(
                Decimal("0.00"),
                tuition.amount_due - tuition.total_paid,
            )

    placements = ClassPlacement.objects.filter(
        student__in=children
    ).select_related(
        "student__user", "school_class", "school_class__academic_year"
    ).order_by("student__user__last_name")

    attendance = Attendance.objects.filter(
        class_placement__student__in=children
    ).select_related(
        "class_placement__student__user",
        "class_placement__school_class"
    ).order_by("-date_attended")[:20]

    submissions = Submission.objects.filter(
        class_placement__student__in=children
    ).select_related(
        "class_placement__student__user",
        "assessment", "assessment__teaching__subject", "grade"
    ).order_by("-assessment__date_due")[:20]

    tuition_records = Tuition.objects.filter(
        class_placement__student__in=children
    ).annotate(
        total_paid=Coalesce(
            Sum("payment__amount_paid"),
            Value(Decimal("0.00")),
            output_field=DecimalField(max_digits=12, decimal_places=2),
        )
    ).select_related(
        "class_placement__student__user"
    ).order_by("-billing_period")

    for record in tuition_records:
        record.balance = record.amount_due - record.total_paid

    payments = Payment.objects.filter(
        guardian=guardian
    ).select_related(
        "tuition__class_placement__student__user"
    ).order_by("-date_paid")[:20]

    return render(request, "portals/guardian.html", {
        "guardian": guardian,
        "children": children,
        "placements": placements,
        "attendance": attendance,
        "submissions": submissions,
        "tuition_records": tuition_records,
        "payments": payments,
    })


@login_required
def teacher_portal(request):
    try:
        teacher = Teacher.objects.select_related("user").get(user=request.user)
    except Teacher.DoesNotExist:
        return HttpResponseForbidden("Teacher access required.")

    teaching_assignments = Teaching.objects.filter(
        teacher=teacher
    ).select_related(
        "school_class", "school_class__academic_year", "subject"
    ).order_by("school_class__class_name", "subject__subject_name")

    class_ids = teaching_assignments.values_list(
        "school_class_id", flat=True
    )

    assessments = Assessment.objects.filter(
        teaching__teacher=teacher
    ).select_related(
        "teaching__school_class", "teaching__subject"
    ).order_by("-date_due")

    attendance = Attendance.objects.filter(
        class_placement__school_class_id__in=class_ids
    ).select_related(
        "class_placement__student__user",
        "class_placement__school_class"
    ).order_by("-date_attended")[:20]

    return render(request, "portals/teacher.html", {
        "teacher": teacher,
        "teaching_assignments": teaching_assignments,
        "assessments": assessments,
        "attendance": attendance,
    })


# STUDENT ASSIGNMENT SUBMISSIONS
@login_required
def student_submission(request, submission_id):
    import os
    import uuid
    import zipfile

    from django.contrib import messages
    from django.core.files.storage import default_storage
    from django.http import HttpResponseForbidden
    from django.shortcuts import get_object_or_404, redirect, render
    from django.utils import timezone
    from django.utils.text import get_valid_filename

    from school.models import Student, Submission

    try:
        student = Student.objects.get(user=request.user)
    except Student.DoesNotExist:
        return HttpResponseForbidden("Student access required.")

    submission = get_object_or_404(
        Submission.objects.select_related(
            "assessment__teaching__subject",
            "assessment__teaching__school_class",
        ),
        submission_id=submission_id,
        class_placement__student=student,
    )

    if submission.status == Submission.Status.GRADED:
        messages.error(request, "This assignment has already been graded.")
        return redirect("student_portal")

    if request.method == "POST":
        assessment = submission.assessment
        uploaded_file = request.FILES.get("assignment_file")

        if submission.status == Submission.Status.GRADED:
            messages.error(request, "This submission has already been graded and cannot be replaced.")

        elif assessment.date_due and timezone.localdate() > assessment.date_due:
            messages.error(request, "The submission deadline has passed.")

        elif not uploaded_file:
            messages.error(request, "Please select a file.")

        elif uploaded_file.size > 10 * 1024 * 1024:
            messages.error(request, "The maximum file size is 10 MB.")

        else:
            extension = os.path.splitext(uploaded_file.name)[1].lower()
            allowed_extensions = {".pdf", ".doc", ".docx", ".txt"}
            valid_file = extension in allowed_extensions

            if valid_file:
                header = uploaded_file.read(8)
                uploaded_file.seek(0)

                if extension == ".pdf":
                    valid_file = header.startswith(b"%PDF-")

                elif extension == ".doc":
                    valid_file = header == bytes.fromhex("D0CF11E0A1B11AE1")

                elif extension == ".docx":
                    try:
                        with zipfile.ZipFile(uploaded_file) as archive:
                            valid_file = "word/document.xml" in archive.namelist()
                    except (zipfile.BadZipFile, OSError):
                        valid_file = False
                    uploaded_file.seek(0)

                elif extension == ".txt":
                    try:
                        uploaded_file.read(4096).decode("utf-8-sig")
                    except UnicodeDecodeError:
                        valid_file = False
                    uploaded_file.seek(0)

            if not valid_file:
                messages.error(request, "The file is invalid or its contents do not match the accepted file type.")
            else:
                safe_name = get_valid_filename(
                    os.path.basename(uploaded_file.name)
                )[:100]

                relative_path = (
                    f"student_submissions/{submission.submission_id}/"
                    f"{uuid.uuid4().hex}_{safe_name}"
                )

                old_path = submission.file_path
                saved_path = default_storage.save(relative_path, uploaded_file)

                submission.file_path = saved_path
                submission.status = Submission.Status.UNGRADED
                submission.save(update_fields=["file_path", "status"])

                if (
                    old_path
                    and old_path.startswith("student_submissions/")
                    and default_storage.exists(old_path)
                ):
                    default_storage.delete(old_path)

                messages.success(request, "Assignment uploaded successfully.")
                return redirect("student_portal")

    return render(request, "portals/student_submission.html", {
        "student": student,
        "submission": submission,
    })

@login_required
def student_file_download(request, submission_id):
    import os

    from django.core.files.storage import default_storage
    from django.http import FileResponse, Http404, HttpResponseForbidden
    from django.shortcuts import get_object_or_404

    from school.models import Student, Submission

    try:
        student = Student.objects.get(user=request.user)
    except Student.DoesNotExist:
        return HttpResponseForbidden("Student access required.")

    submission = get_object_or_404(
        Submission,
        submission_id=submission_id,
        class_placement__student=student,
    )

    file_path = submission.file_path

    if (
        not file_path
        or not file_path.startswith("student_submissions/")
        or not default_storage.exists(file_path)
    ):
        raise Http404("Submission file not found.")

    return FileResponse(
        default_storage.open(file_path, "rb"),
        as_attachment=True,
        filename=os.path.basename(file_path),
    )
