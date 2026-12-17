from sqlalchemy import text
from database import crm_engine


def create_crm_tables():

    sql = """

    IF NOT EXISTS (
        SELECT * FROM sys.tables 
        WHERE name = 'PatientProfile'
    )
    BEGIN

        CREATE TABLE dbo.PatientProfile
        (
            PatientId INT IDENTITY(1,1) PRIMARY KEY,

            NationalCode VARCHAR(20) NULL,
            Mobile VARCHAR(20) NULL,

            FirstName NVARCHAR(100) NULL,
            LastName NVARCHAR(100) NULL,
            FatherName NVARCHAR(100) NULL,

            Gender NVARCHAR(20) NULL,
            BirthDate VARCHAR(20) NULL,

            IsLoyal BIT DEFAULT 0,
            LoyaltyScore INT DEFAULT 0,

            Notes NVARCHAR(MAX) NULL,

            CreatedDate DATETIME DEFAULT GETDATE(),

            CONSTRAINT UQ_Patient_NationalMobile 
            UNIQUE(NationalCode,Mobile)

        )

    END


    IF NOT EXISTS (
        SELECT * FROM sys.tables 
        WHERE name = 'PatientVisit'
    )
    BEGIN

        CREATE TABLE dbo.PatientVisit
        (
            VisitId INT IDENTITY(1,1) PRIMARY KEY,

            PatientId INT NOT NULL,

            CodeFacHeder INT NULL,

            VisitDate DATETIME DEFAULT GETDATE(),

            TotalAmount BIGINT DEFAULT 0,

            PaidAmount BIGINT DEFAULT 0,

            DebtAmount AS (TotalAmount-PaidAmount),

            CONSTRAINT FK_Visit_Patient
            FOREIGN KEY(PatientId)
            REFERENCES dbo.PatientProfile(PatientId)

        )

    END



    IF NOT EXISTS (
        SELECT * FROM sys.tables 
        WHERE name = 'PatientNotes'
    )
    BEGIN

        CREATE TABLE dbo.PatientNotes
        (
            NoteId INT IDENTITY(1,1) PRIMARY KEY,

            PatientId INT,

            NoteText NVARCHAR(MAX),

            CreatedDate DATETIME DEFAULT GETDATE(),

            UserName VARCHAR(50)

        )

    END



    IF NOT EXISTS (
        SELECT * FROM sys.tables 
        WHERE name = 'PatientSyncLog'
    )
    BEGIN

        CREATE TABLE dbo.PatientSyncLog
        (
            Id INT IDENTITY(1,1) PRIMARY KEY,

            SyncDate DATETIME DEFAULT GETDATE(),

            TableName VARCHAR(100),

            RecordsCount INT,

            Status VARCHAR(20),

            Message NVARCHAR(500)

        )

    END


    """

    with crm_engine.connect() as conn:
        conn.execute(text(sql))
        conn.commit()

    print("✅ CRM Tables checked / created successfully")



if __name__ == "__main__":
    create_crm_tables()