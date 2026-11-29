      *> ============================================================
      *> PAYROLL: gross pay -> banded tax -> net pay.
      *> The hero demo. Tax uses ROUNDED, which in COBOL means
      *> round half AWAY from zero (not banker's rounding).
      *>
      *> Input  (one line, 13 chars, fixed width):
      *>   cols 1-6   EMP-ID   PIC X(6)
      *>   cols 7-13  GROSS    PIC 9(5)V99   (implied decimal point)
      *>   e.g. "EMP0010001005" -> EMP001, gross 10.05
      *>
      *> Output (one line):
      *>   EMP-ID GROSS TAX NET   e.g. "EMP001 00010.05 00001.01 00009.04"
      *>
      *> Tax bands:
      *>   first 1,000.00          10%
      *>   1,000.01 - 4,000.00     25%
      *>   above 4,000.00          35%
      *> ============================================================
       IDENTIFICATION DIVISION.
       PROGRAM-ID. PAYROLL.

       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01  IN-REC.
           05  IN-EMP-ID          PIC X(6).
           05  IN-GROSS           PIC 9(5)V99.

       01  WS-TAX                 PIC 9(5)V99.
       01  WS-NET                 PIC 9(5)V99.

       01  OUT-REC.
           05  OUT-EMP-ID         PIC X(6).
           05  FILLER             PIC X     VALUE SPACE.
           05  OUT-GROSS          PIC 9(5).99.
           05  FILLER             PIC X     VALUE SPACE.
           05  OUT-TAX            PIC 9(5).99.
           05  FILLER             PIC X     VALUE SPACE.
           05  OUT-NET            PIC 9(5).99.

       PROCEDURE DIVISION.
       MAIN-PARA.
           ACCEPT IN-REC.

           IF IN-GROSS <= 1000.00
               COMPUTE WS-TAX ROUNDED = IN-GROSS * 0.10
           ELSE
               IF IN-GROSS <= 4000.00
                   COMPUTE WS-TAX ROUNDED =
                       100.00 + (IN-GROSS - 1000.00) * 0.25
               ELSE
                   COMPUTE WS-TAX ROUNDED =
                       850.00 + (IN-GROSS - 4000.00) * 0.35
               END-IF
           END-IF.

           COMPUTE WS-NET = IN-GROSS - WS-TAX.

           MOVE IN-EMP-ID TO OUT-EMP-ID.
           MOVE IN-GROSS  TO OUT-GROSS.
           MOVE WS-TAX    TO OUT-TAX.
           MOVE WS-NET    TO OUT-NET.
           DISPLAY OUT-REC.
           STOP RUN.
