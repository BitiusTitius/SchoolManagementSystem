-- SCHOOL STUFF

CREATE TABLE Student (
	UserID INT UNIQUE NOT NULL,
	StudentNumber CHAR(10) PRIMARY KEY, -- since we binusians have 10 digit student id's
    FOREIGN KEY (UserID) REFERENCES User (UserID)
		ON DELETE RESTRICT
        ON UPDATE CASCADE
) ENGINE=InnoDB; 

CREATE TABLE Teacher (
	UserID INT UNIQUE NOT NULL,
	TeacherNumber CHAR(10) PRIMARY KEY,
    FOREIGN KEY (UserID) REFERENCES User (UserID)
		ON DELETE RESTRICT
        ON UPDATE CASCADE
) ENGINE=InnoDB;

CREATE TABLE Admin (
	UserID INT UNIQUE NOT NULL,
	AdminNumber CHAR(10) PRIMARY KEY,
    FOREIGN KEY (UserID) REFERENCES User (UserID)
		ON DELETE RESTRICT
        ON UPDATE CASCADE
) ENGINE=InnoDB;

CREATE TABLE Guardian (
	UserID INT UNIQUE NOT NULL,
	GuardianNumber CHAR(10) PRIMARY KEY,
    FOREIGN KEY (UserID) REFERENCES User (UserID)
		ON DELETE RESTRICT
        ON UPDATE CASCADE
) ENGINE=InnoDB;

CREATE TABLE StudentGuardian (
	StudentNumber CHAR(10) NOT NULL,
    GuardianNumber CHAR(10) NOT NULL,
    RelationshipType VARCHAR(50),
    IsPrimary BOOLEAN DEFAULT FALSE,
    PRIMARY KEY (StudentNumber, GuardianNumber),
    
    CONSTRAINT FK_Student FOREIGN KEY (StudentNumber) REFERENCES Student (StudentNumber)
		ON DELETE RESTRICT
        ON UPDATE CASCADE,
    CONSTRAINT FK_Guardian FOREIGN KEY (GuardianNumber) REFERENCES Guardian (GuardianNumber)
		ON DELETE RESTRICT
        ON UPDATE CASCADE
) ENGINE=InnoDB;

-- CLASS MANAGEMENT

CREATE TABLE Subject (
	SubjectID VARCHAR(20) PRIMARY KEY,
    SubjectName VARCHAR(50) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE AcademicYear (
	AcademicYearID VARCHAR(20) PRIMARY KEY,
    YearName VARCHAR(50),
    DateStart DATE NOT NULL,
    DateEnd DATE NOT NULL,
    
    CONSTRAINT DateStart CHECK (DateStart < DateEnd),
    CONSTRAINT DateEnd CHECK (DateEnd > DateStart)
) ENGINE=InnoDB;

CREATE TABLE Class (
	ClassID INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    AcademicYearID VARCHAR(20) NOT NULL,
    HomeroomTeacher CHAR(10) NOT NULL,
	ClassName VARCHAR(50),
    GradeLevel CHAR(2),
    
    FOREIGN KEY (AcademicYearID) REFERENCES AcademicYear (AcademicYearID)
		ON DELETE RESTRICT
        ON UPDATE CASCADE,
    FOREIGN KEY (HomeroomTeacher) REFERENCES Teacher (TeacherNumber)
		ON DELETE RESTRICT
        ON UPDATE CASCADE,
    
	CONSTRAINT NoDuplicates UNIQUE (AcademicYearID, ClassName) -- no class with the same name shall appear in one academic year
) ENGINE=InnoDB;

CREATE TABLE ClassPlacement (
	ClassPlacementID INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    StudentID CHAR(10) NOT NULL,
	ClassID INT UNSIGNED NOT NULL,
    Status ENUM('Active', 'Transferred', 'Completed', 'Withdrawn') NOT NULL DEFAULT 'Active',
    DateAssigned DATE NOT NULL,
    
	FOREIGN KEY (StudentID) REFERENCES Student (StudentNumber)
		ON DELETE RESTRICT
        ON UPDATE CASCADE,
    FOREIGN KEY (ClassID) REFERENCES Class (ClassID)
		ON DELETE RESTRICT
        ON UPDATE CASCADE,
    
    CONSTRAINT NoDuplicates UNIQUE (ClassID, StudentID) -- no student shall be in the same class more than once
) ENGINE=InnoDB;

CREATE TABLE Teaching (
	TeachingID INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    TeacherID CHAR(10) NOT NULL,
    ClassID INT UNSIGNED NOT NULL,
    SubjectID VARCHAR(20) NOT NULL,
    
    FOREIGN KEY (TeacherID) REFERENCES Teacher (TeacherNumber)
		ON DELETE RESTRICT
        ON UPDATE CASCADE,
    FOREIGN KEY (ClassID) REFERENCES Class (ClassID)
		ON DELETE RESTRICT
        ON UPDATE CASCADE,
    FOREIGN KEY (SubjectID) REFERENCES Subject (SubjectID)
		ON DELETE RESTRICT
        ON UPDATE CASCADE,
        
    UNIQUE (ClassID, SubjectID) -- one subject can only be taught once per class
) ENGINE=InnoDB;

CREATE TABLE Attendance (
	AttendanceID INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    ClassPlacementID INT UNSIGNED NOT NULL,
    Status ENUM('Present', 'Late', 'Excused', 'Absent') NOT NULL,
    DateAttended DATE NOT NULL,
    
    FOREIGN KEY (ClassPlacementID) REFERENCES ClassPlacement (ClassPlacementID)
		ON DELETE RESTRICT
        ON UPDATE CASCADE,
    
    UNIQUE (ClassPlacementID, DateAttended) -- prevents duplicate attendance records on the same day
) ENGINE=InnoDB;

-- TUITION MANAGEMENT

CREATE TABLE Tuition (
	TuitionID INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    ClassPlacementID INT UNSIGNED NOT NULL,
    billing_period VARCHAR(30) NOT NULL,
    AmountDue DECIMAL(10, 2) NOT NULL,
    Status ENUM('Paid', 'Unpaid', 'Not paid in full') NOT NULL DEFAULT 'Unpaid',
    DateDue DATE NOT NULL,
    
    UNIQUE (ClassPlacementID, billing_period), -- no duplicate tuition stuff for the same billing period
    
    FOREIGN KEY (ClassPlacementID) REFERENCES ClassPlacement (ClassPlacementID)
		ON DELETE RESTRICT
        ON UPDATE CASCADE
) ENGINE=InnoDB;

CREATE TABLE Payment (
	PaymentID INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    TuitionID INT UNSIGNED,
    GuardianID CHAR(10) NOT NULL,
    AmountPaid DECIMAL(10, 2) NOT NULL,
    Method VARCHAR(50),
    DatePaid DATE NOT NULL,
    
    FOREIGN KEY (TuitionID) REFERENCES Tuition (TuitionID)
		ON DELETE RESTRICT
        ON UPDATE CASCADE,
    FOREIGN KEY (GuardianID) REFERENCES Guardian (GuardianNumber)
		ON DELETE RESTRICT
        ON UPDATE CASCADE,
        
	CONSTRAINT PositivePaymentAmount CHECK (AmountPaid > 0)
) ENGINE=InnoDB;

-- ASSIGNMENT MANAGEMENT

CREATE TABLE Assessment (
	AssessmentID INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    TeachingID INT UNSIGNED NOT NULL,
    Title VARCHAR(50),
    Semester VARCHAR(2),
    Type VARCHAR(30),
    MaxScore TINYINT UNSIGNED,
    DateDue DATE,
    
    FOREIGN KEY (TeachingID) REFERENCES Teaching (TeachingID)
		ON DELETE RESTRICT
        ON UPDATE CASCADE
) ENGINE=InnoDB;

CREATE TABLE Submission (
	SubmissionID INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    AssessmentID INT UNSIGNED NOT NULL,
    ClassPlacementID INT UNSIGNED NOT NULL,
    Status ENUM('Graded', 'Ungraded') NOT NULL DEFAULT 'Ungraded',
    FilePath VARCHAR(255) NOT NULL,
    
	FOREIGN KEY (AssessmentID) REFERENCES Assessment (AssessmentID)
		ON DELETE RESTRICT
        ON UPDATE CASCADE,
	FOREIGN KEY (ClassPlacementID) REFERENCES ClassPlacement (ClassPlacementID)
		ON DELETE RESTRICT
        ON UPDATE CASCADE,
        
	CONSTRAINT OneSubmission UNIQUE (AssessmentID, ClassPlacementID)
) ENGINE=InnoDB;

CREATE TABLE Grade (
	GradeID INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    SubmissionID INT UNSIGNED UNIQUE NOT NULL,
    Score TINYINT UNSIGNED,
    Feedback VARCHAR(1024),
    DateGraded DATE,
    
	FOREIGN KEY (SubmissionID) REFERENCES Submission (SubmissionID)
		ON DELETE RESTRICT
        ON UPDATE CASCADE
) ENGINE=InnoDB
