from django.db import models

# Create your models here.

from users.models import User


class Student(models.Model):
    user = models.OneToOneField(
        User, on_delete=models.PROTECT,
        db_column='UserID', related_name='student_profile'
    )
    student_number = models.CharField(
        max_length=10, primary_key=True, db_column='StudentNumber'
    )

    class Meta:
        db_table = 'Student'
        managed = False

    def __str__(self):
        return self.student_number

class Teacher(models.Model):
    user = models.OneToOneField(
        User, on_delete=models.PROTECT,
        db_column='UserID', related_name='teacher_profile'
    )
    teacher_number = models.CharField(
        max_length=10, primary_key=True, db_column='TeacherNumber'
    )

    class Meta:
        db_table = 'Teacher'
        managed = False

    def __str__(self):
        return self.teacher_number

class AdminProfile(models.Model):
    user = models.OneToOneField(
        User, on_delete=models.PROTECT,
        db_column='UserID', related_name='admin_profile'
    )
    admin_number = models.CharField(
        max_length=10, primary_key=True, db_column='AdminNumber'
    )

    class Meta:
        db_table = 'Admin'
        managed = False

    def __str__(self):
        return self.admin_number

class Guardian(models.Model):
    user = models.OneToOneField(
        User, on_delete=models.PROTECT,
        db_column='UserID', related_name='guardian_profile'
    )
    guardian_number = models.CharField(
        max_length=10, primary_key=True, db_column='GuardianNumber'
    )

    class Meta:
        db_table = 'Guardian'
        managed = False

    def __str__(self):
        return self.guardian_number

class StudentGuardian(models.Model):
    student = models.ForeignKey(
        Student, on_delete=models.PROTECT,
        db_column='StudentNumber', to_field='student_number'
    )
    guardian = models.ForeignKey(
        Guardian, on_delete=models.PROTECT,
        db_column='GuardianNumber', to_field='guardian_number'
    )
    relationship_type = models.CharField(
        max_length=50, null=True, blank=True,
        db_column='RelationshipType'
    )
    is_primary = models.BooleanField(
        default=False, null=True, db_column='IsPrimary'
    )

    pk = models.CompositePrimaryKey('student', 'guardian')

    class Meta:
        db_table = 'StudentGuardian'
        managed = False

    def __str__(self):
        return f"{self.student} - {self.guardian}"

class Subject(models.Model):
    subject_id = models.CharField(
        max_length=20, primary_key=True, db_column='SubjectID'
    )
    subject_name = models.CharField(
        max_length=50, db_column='SubjectName'
    )

    class Meta:
        db_table = 'Subject'
        managed = False

    def __str__(self):
        return self.subject_name

class AcademicYear(models.Model):
    academic_year_id = models.CharField(
        max_length=20, primary_key=True, db_column='AcademicYearID'
    )
    year_name = models.CharField(
        max_length=50, null=True, blank=True, db_column='YearName'
    )
    date_start = models.DateField(db_column='DateStart')
    date_end = models.DateField(db_column='DateEnd')

    class Meta:
        db_table = 'AcademicYear'
        managed = False

    def __str__(self):
        return self.year_name or self.academic_year_id

class SchoolClass(models.Model):
    class_id = models.AutoField(
        primary_key=True, db_column='ClassID'
    )
    academic_year = models.ForeignKey(
        AcademicYear, on_delete=models.PROTECT,
        db_column='AcademicYearID'
    )
    homeroom_teacher = models.ForeignKey(
        Teacher, on_delete=models.PROTECT,
        db_column='HomeroomTeacher', to_field='teacher_number'
    )
    class_name = models.CharField(
        max_length=50, null=True, blank=True, db_column='ClassName'
    )
    grade_level = models.CharField(
        max_length=2, null=True, blank=True, db_column='GradeLevel'
    )

    class Meta:
        db_table = 'Class'
        managed = False
        unique_together = [('academic_year', 'class_name')]

    def __str__(self):
        return self.class_name or str(self.class_id)

class ClassPlacement(models.Model):
    class Status(models.TextChoices):
        ACTIVE = 'Active', 'Active'
        TRANSFERRED = 'Transferred', 'Transferred'
        COMPLETED = 'Completed', 'Completed'
        WITHDRAWN = 'Withdrawn', 'Withdrawn'

    class_placement_id = models.AutoField(
        primary_key=True, db_column='ClassPlacementID'
    )
    student = models.ForeignKey(
        Student, on_delete=models.PROTECT,
        db_column='StudentID', to_field='student_number'
    )
    school_class = models.ForeignKey(
        SchoolClass, on_delete=models.PROTECT, db_column='ClassID'
    )
    status = models.CharField(
        max_length=11, choices=Status.choices,
        default=Status.ACTIVE, db_column='Status'
    )
    date_assigned = models.DateField(db_column='DateAssigned')

    class Meta:
        db_table = 'ClassPlacement'
        managed = False
        unique_together = [('school_class', 'student')]

    def __str__(self):
        return f"{self.student} - {self.school_class}"

class Teaching(models.Model):
    teaching_id = models.AutoField(
        primary_key=True, db_column='TeachingID'
    )
    teacher = models.ForeignKey(
        Teacher, on_delete=models.PROTECT,
        db_column='TeacherID', to_field='teacher_number'
    )
    school_class = models.ForeignKey(
        SchoolClass, on_delete=models.PROTECT, db_column='ClassID'
    )
    subject = models.ForeignKey(
        Subject, on_delete=models.PROTECT, db_column='SubjectID'
    )

    class Meta:
        db_table = 'Teaching'
        managed = False
        unique_together = [('school_class', 'subject')]

    def __str__(self):
        return f"{self.teacher} - {self.subject}"

class Attendance(models.Model):
    class Status(models.TextChoices):
        PRESENT = 'Present', 'Present'
        LATE = 'Late', 'Late'
        EXCUSED = 'Excused', 'Excused'
        ABSENT = 'Absent', 'Absent'

    attendance_id = models.AutoField(
        primary_key=True, db_column='AttendanceID'
    )
    class_placement = models.ForeignKey(
        ClassPlacement, on_delete=models.PROTECT,
        db_column='ClassPlacementID'
    )
    status = models.CharField(
        max_length=7, choices=Status.choices, db_column='Status'
    )
    date_attended = models.DateField(db_column='DateAttended')

    class Meta:
        db_table = 'Attendance'
        managed = False
        unique_together = [('class_placement', 'date_attended')]

    def __str__(self):
        return f"{self.class_placement} - {self.date_attended}"

class Tuition(models.Model):
    class Status(models.TextChoices):
        PAID = 'Paid', 'Paid'
        UNPAID = 'Unpaid', 'Unpaid'
        PARTIAL = 'Not paid in full', 'Not paid in full'

    tuition_id = models.AutoField(
        primary_key=True, db_column='TuitionID'
    )
    class_placement = models.ForeignKey(
        ClassPlacement, on_delete=models.PROTECT,
        db_column='ClassPlacementID'
    )
    billing_period = models.CharField(max_length=30)
    amount_due = models.DecimalField(
        max_digits=10, decimal_places=2, db_column='AmountDue'
    )
    status = models.CharField(
        max_length=16, choices=Status.choices,
        default=Status.UNPAID, db_column='Status'
    )
    date_due = models.DateField(db_column='DateDue')

    class Meta:
        db_table = 'Tuition'
        managed = False
        unique_together = [('class_placement', 'billing_period')]

    def __str__(self):
        return f"{self.class_placement} - {self.billing_period}"

class Payment(models.Model):
    payment_id = models.AutoField(
        primary_key=True, db_column='PaymentID'
    )
    tuition = models.ForeignKey(
        Tuition, on_delete=models.PROTECT,
        db_column='TuitionID', null=True, blank=True
    )
    guardian = models.ForeignKey(
        Guardian, on_delete=models.PROTECT,
        db_column='GuardianID', to_field='guardian_number'
    )
    amount_paid = models.DecimalField(
        max_digits=10, decimal_places=2, db_column='AmountPaid'
    )
    method = models.CharField(
        max_length=50, null=True, blank=True, db_column='Method'
    )
    date_paid = models.DateField(db_column='DatePaid')

    class Meta:
        db_table = 'Payment'
        managed = False

    def __str__(self):
        return str(self.payment_id)

class Assessment(models.Model):
    assessment_id = models.AutoField(
        primary_key=True, db_column='AssessmentID'
    )
    teaching = models.ForeignKey(
        Teaching, on_delete=models.PROTECT, db_column='TeachingID'
    )
    title = models.CharField(
        max_length=50, null=True, blank=True
    )
    semester = models.CharField(
        max_length=2, null=True, blank=True
    )
    type = models.CharField(
        max_length=30, null=True, blank=True
    )
    max_score = models.PositiveSmallIntegerField(
        null=True, blank=True, db_column='MaxScore'
    )
    date_due = models.DateField(
        null=True, blank=True, db_column='DateDue'
    )

    class Meta:
        db_table = 'Assessment'
        managed = False

    def __str__(self):
        return self.title or str(self.assessment_id)


class Submission(models.Model):
    class Status(models.TextChoices):
        GRADED = 'Graded', 'Graded'
        UNGRADED = 'Ungraded', 'Ungraded'

    submission_id = models.AutoField(
        primary_key=True, db_column='SubmissionID'
    )
    assessment = models.ForeignKey(
        Assessment, on_delete=models.PROTECT, db_column='AssessmentID'
    )
    class_placement = models.ForeignKey(
        ClassPlacement, on_delete=models.PROTECT,
        db_column='ClassPlacementID'
    )
    status = models.CharField(
        max_length=8, choices=Status.choices,
        default=Status.UNGRADED, db_column='Status'
    )
    file_path = models.CharField(max_length=255, db_column='FilePath')

    class Meta:
        db_table = 'Submission'
        managed = False
        unique_together = [('assessment', 'class_placement')]

    def __str__(self):
        return str(self.submission_id)


class Grade(models.Model):
    grade_id = models.AutoField(
        primary_key=True, db_column='GradeID'
    )
    submission = models.OneToOneField(
        Submission, on_delete=models.PROTECT, db_column='SubmissionID'
    )
    score = models.PositiveSmallIntegerField(
        null=True, blank=True
    )
    feedback = models.CharField(
        max_length=1024, null=True, blank=True
    )
    date_graded = models.DateField(
        null=True, blank=True, db_column='DateGraded'
    )

    class Meta:
        db_table = 'Grade'
        managed = False

    def __str__(self):
        return str(self.grade_id)
