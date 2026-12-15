from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

User = get_user_model()


class AccountForm(forms.Form):
    role_number = forms.CharField(
        max_length=10,
        min_length=10,
        label="Identification number",
    )
    first_name = forms.CharField(max_length=20)
    last_name = forms.CharField(max_length=30)
    email = forms.EmailField(max_length=255)
    gender = forms.ChoiceField(choices=User._meta.get_field("gender").choices)

    password = forms.CharField(
        required=False,
        widget=forms.PasswordInput,
        label="Password",
    )
    confirm_password = forms.CharField(
        required=False,
        widget=forms.PasswordInput,
        label="Confirm password",
    )

    def __init__(self, *args, user=None, editing=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.editing = editing

        for field in self.fields.values():
            if isinstance(field.widget, forms.Select):
                field.widget.attrs["class"] = "form-select"
            else:
                field.widget.attrs["class"] = "form-control"

        if editing:
            self.fields["role_number"].disabled = True
            self.fields["password"].help_text = (
                "Leave blank to keep the current password."
            )
        else:
            self.fields["password"].required = True
            self.fields["confirm_password"].required = True

    def clean_email(self):
        email = User.objects.normalize_email(self.cleaned_data["email"])

        existing = User.objects.filter(email__iexact=email)

        if self.user:
            existing = existing.exclude(pk=self.user.pk)

        if existing.exists():
            raise forms.ValidationError(
                "This email address is already registered."
            )

        return email

    def clean(self):
        cleaned = super().clean()

        password = cleaned.get("password")
        confirmation = cleaned.get("confirm_password")

        if password or not self.editing:
            if password != confirmation:
                self.add_error(
                    "confirm_password",
                    "The passwords do not match.",
                )

            if password:
                candidate = self.user or User(
                    first_name=cleaned.get("first_name", ""),
                    last_name=cleaned.get("last_name", ""),
                    email=cleaned.get("email", ""),
                )

                try:
                    validate_password(password, user=candidate)
                except ValidationError as error:
                    self.add_error("password", error)

        return cleaned


from school.models import Guardian, Student, StudentGuardian


class GuardianLinkForm(forms.Form):
    guardian = forms.ModelChoiceField(
        queryset=Guardian.objects.select_related("user").order_by(
            "user__last_name",
            "user__first_name",
        ),
        empty_label="Select a guardian",
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    relationship_type = forms.CharField(
        max_length=50,
        required=False,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "e.g. Father, Mother, Legal guardian",
        }),
    )

    is_primary = forms.BooleanField(
        required=False,
        label="Primary contact",
    )

    def __init__(self, *args, student=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.student = student
        self.fields["guardian"].label_from_instance = (
            lambda guardian: f"{guardian.user.get_full_name()} ({guardian.guardian_number})"
        )

    def clean_guardian(self):
        guardian = self.cleaned_data["guardian"]

        if StudentGuardian.objects.filter(
            student=self.student,
            guardian=guardian,
        ).exists():
            raise forms.ValidationError(
                "This guardian is already linked to this student."
            )

        return guardian


class StudentLinkForm(forms.Form):
    student = forms.ModelChoiceField(
        queryset=Student.objects.select_related("user").order_by(
            "user__last_name", "user__first_name"
        ),
        empty_label="Select a student",
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    relationship_type = forms.CharField(
        max_length=50,
        required=False,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "e.g. Mother, Father, Legal guardian",
        }),
    )

    is_primary = forms.BooleanField(
        required=False,
        label="Primary contact",
    )

    def __init__(self, *args, guardian=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.guardian = guardian
        self.fields["student"].label_from_instance = (
            lambda student: (
                f"{student.user.get_full_name()} ({student.student_number})"
            )
        )

    def clean_student(self):
        student = self.cleaned_data["student"]

        if StudentGuardian.objects.filter(
            student=student,
            guardian=self.guardian,
        ).exists():
            raise forms.ValidationError(
                "This student is already linked to this guardian."
            )

        return student


# Academic management forms
from school.models import AcademicYear, Subject, SchoolClass, Teacher


class AcademicYearForm(forms.ModelForm):
    class Meta:
        model = AcademicYear
        fields = ["academic_year_id", "year_name", "date_start", "date_end"]
        widgets = {
            "date_start": forms.DateInput(attrs={"type": "date"}),
            "date_end": forms.DateInput(attrs={"type": "date"}),
        }

    def clean(self):
        cleaned = super().clean()
        start = cleaned.get("date_start")
        end = cleaned.get("date_end")
        if start and end and start >= end:
            raise forms.ValidationError("The end date must be after the start date.")
        return cleaned


class SubjectForm(forms.ModelForm):
    class Meta:
        model = Subject
        fields = ["subject_id", "subject_name"]


class SchoolClassForm(forms.ModelForm):
    class Meta:
        model = SchoolClass
        fields = [
            "academic_year",
            "class_name",
            "grade_level",
            "homeroom_teacher",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["academic_year"].queryset = AcademicYear.objects.order_by(
            "-date_start"
        )
        self.fields["homeroom_teacher"].queryset = Teacher.objects.select_related(
            "user"
        ).order_by("user__last_name", "user__first_name")
        self.fields["homeroom_teacher"].label_from_instance = (
            lambda teacher: f"{teacher.user.get_full_name()} ({teacher.teacher_number})"
        )



# Class placement and teaching assignment forms
from school.models import ClassPlacement, Teaching, Student, SchoolClass


class ClassPlacementForm(forms.ModelForm):
    class Meta:
        model = ClassPlacement
        fields = ["student", "school_class", "status", "date_assigned"]
        widgets = {
            "date_assigned": forms.DateInput(attrs={"type": "date"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["student"].queryset = Student.objects.select_related(
            "user"
        ).order_by("user__last_name", "user__first_name")
        self.fields["student"].label_from_instance = (
            lambda student: f"{student.user.get_full_name()} ({student.student_number})"
        )
        self.fields["school_class"].queryset = SchoolClass.objects.select_related(
            "academic_year"
        ).order_by("-academic_year__date_start", "class_name")


class TeachingForm(forms.ModelForm):
    class Meta:
        model = Teaching
        fields = ["teacher", "school_class", "subject"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["teacher"].queryset = Teacher.objects.select_related(
            "user"
        ).order_by("user__last_name", "user__first_name")
        self.fields["teacher"].label_from_instance = (
            lambda teacher: f"{teacher.user.get_full_name()} ({teacher.teacher_number})"
        )
        self.fields["school_class"].queryset = SchoolClass.objects.select_related(
            "academic_year"
        ).order_by("-academic_year__date_start", "class_name")
        self.fields["subject"].queryset = Subject.objects.order_by("subject_name")


from school.models import Assessment, Teaching, Grade


class AssessmentForm(forms.ModelForm):
    class Meta:
        model = Assessment
        fields = [
            "teaching",
            "title",
            "semester",
            "type",
            "max_score",
            "date_due",
        ]
        widgets = {
            "date_due": forms.DateInput(attrs={"type": "date"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["teaching"].queryset = Teaching.objects.select_related(
            "teacher__user", "school_class__academic_year", "subject"
        ).order_by("school_class__class_name", "subject__subject_name")

    def clean_max_score(self):
        score = self.cleaned_data.get("max_score")
        if score is not None and not 1 <= score <= 255:
            raise forms.ValidationError(
                "Maximum score must be between 1 and 255."
            )
        return score


class GradeForm(forms.ModelForm):
    class Meta:
        model = Grade
        fields = ["score", "feedback", "date_graded"]
        widgets = {
            "date_graded": forms.DateInput(attrs={"type": "date"}),
            "feedback": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, submission=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.submission = submission

    def clean_score(self):
        score = self.cleaned_data.get("score")

        if score is None:
            return score

        if not 0 <= score <= 255:
            raise forms.ValidationError(
                "Score must be between 0 and 255."
            )

        if (
            self.submission
            and self.submission.assessment.max_score is not None
            and score > self.submission.assessment.max_score
        ):
            raise forms.ValidationError(
                f"Score cannot exceed {self.submission.assessment.max_score}."
            )

        return score


# Tuition and payment forms
from decimal import Decimal
from school.models import Tuition, Payment, Guardian, StudentGuardian


class TuitionGenerationForm(forms.Form):
    billing_period = forms.RegexField(
        regex=r"^\d{4}-(0[1-9]|1[0-2])$",
        max_length=7,
        help_text="Use YYYY-MM format, for example 2026-12.",
    )
    amount_due = forms.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.01"),
    )
    date_due = forms.DateField(
        widget=forms.DateInput(attrs={"type": "date"}),
    )


class PaymentForm(forms.ModelForm):
    class Meta:
        model = Payment
        fields = ["guardian", "amount_paid", "method", "date_paid"]
        widgets = {
            "date_paid": forms.DateInput(attrs={"type": "date"}),
        }

    def __init__(self, *args, tuition=None, outstanding=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.tuition = tuition
        self.outstanding = outstanding

        if tuition:
            guardian_ids = StudentGuardian.objects.filter(
                student=tuition.class_placement.student
            ).values("guardian_id")

            self.fields["guardian"].queryset = Guardian.objects.filter(
                pk__in=guardian_ids
            ).select_related("user").order_by(
                "user__last_name", "user__first_name"
            )
        else:
            self.fields["guardian"].queryset = Guardian.objects.none()

        self.fields["guardian"].label_from_instance = lambda guardian: (
            f"{guardian.user.first_name} {guardian.user.last_name} "
            f"({guardian.guardian_number})"
        )

    def clean_amount_paid(self):
        amount = self.cleaned_data.get("amount_paid")

        if amount is not None and self.outstanding is not None:
            if amount > self.outstanding:
                raise forms.ValidationError(
                    f"Payment cannot exceed the outstanding balance of "
                    f"{self.outstanding}."
                )

        return amount


# Tuition and payment forms
from decimal import Decimal
from school.models import Tuition, Payment, Guardian, StudentGuardian


class TuitionGenerationForm(forms.Form):
    billing_period = forms.RegexField(
        regex=r"^\d{4}-(0[1-9]|1[0-2])$",
        max_length=7,
        help_text="Use YYYY-MM format, for example 2026-12.",
    )
    amount_due = forms.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.01"),
    )
    date_due = forms.DateField(
        widget=forms.DateInput(attrs={"type": "date"}),
    )


class PaymentForm(forms.ModelForm):
    class Meta:
        model = Payment
        fields = ["guardian", "amount_paid", "method", "date_paid"]
        widgets = {
            "date_paid": forms.DateInput(attrs={"type": "date"}),
        }

    def __init__(self, *args, tuition=None, outstanding=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.tuition = tuition
        self.outstanding = outstanding

        if tuition:
            guardian_ids = StudentGuardian.objects.filter(
                student=tuition.class_placement.student
            ).values("guardian_id")

            self.fields["guardian"].queryset = Guardian.objects.filter(
                pk__in=guardian_ids
            ).select_related("user").order_by(
                "user__last_name", "user__first_name"
            )
        else:
            self.fields["guardian"].queryset = Guardian.objects.none()

        self.fields["guardian"].label_from_instance = lambda guardian: (
            f"{guardian.user.first_name} {guardian.user.last_name} "
            f"({guardian.guardian_number})"
        )

    def clean_amount_paid(self):
        amount = self.cleaned_data.get("amount_paid")

        if amount is not None and self.outstanding is not None:
            if amount > self.outstanding:
                raise forms.ValidationError(
                    f"Payment cannot exceed the outstanding balance of "
                    f"{self.outstanding}."
                )

        return amount


class GuardianPaymentForm(forms.Form):
    amount_paid = forms.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.01"),
        label="Payment amount",
    )
    method = forms.ChoiceField(
        choices=[
            ("Bank Transfer", "Bank Transfer"),
            ("Cash", "Cash"),
            ("E-Wallet", "E-Wallet"),
            ("Credit/Debit Card", "Credit/Debit Card"),
        ],
        label="Payment method",
    )
