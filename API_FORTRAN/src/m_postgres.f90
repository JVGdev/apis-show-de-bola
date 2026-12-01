MODULE m_postgres
        USE m_c_bridge
        USE, INTRINSIC :: ISO_FORTRAN_ENV, ONLY: ERROR_UNIT

        IMPLICIT NONE

        PRIVATE
                ! Começou a gambiarrada... Hardcodei os define da libpq mesmo.
                INTEGER(C_INT), PARAMETER :: CONNECTION_OK    = 0
                INTEGER(C_INT), PARAMETER :: PGRES_COMMAND_OK = 1
                INTEGER(C_INT), PARAMETER :: PGRES_TUPLES_OK  = 2
                INTEGER(C_INT), PARAMETER :: PG_DIAG_SQLSTATE = ICHAR('C')

                TYPE(C_PTR) :: connection = C_NULL_PTR

                INTERFACE
                        TYPE(C_PTR) FUNCTION PQconnectdb(conninfo) BIND(C, NAME="PQconnectdb")
                                IMPORT :: C_PTR, C_CHAR
                                CHARACTER(KIND=C_CHAR), DIMENSION(*), INTENT(IN) :: conninfo
                        END FUNCTION

                        INTEGER(C_INT) FUNCTION PQstatus(conn) BIND(C, NAME="PQstatus")
                                IMPORT :: C_INT, C_PTR
                                TYPE(C_PTR), VALUE :: conn
                        END FUNCTION

                        SUBROUTINE PQfinish(conn) BIND(C, NAME="PQfinish")
                                IMPORT :: C_PTR
                                TYPE(C_PTR), VALUE :: conn
                        END SUBROUTINE
                        
                        SUBROUTINE PQreset(conn) BIND(C, NAME="PQreset")
                                IMPORT :: C_PTR
                                TYPE(C_PTR), VALUE :: conn
                        END SUBROUTINE

                        TYPE(C_PTR) FUNCTION PQexec(conn, query) BIND(C, NAME="PQexec")
                                IMPORT :: C_PTR, C_CHAR
                                TYPE(C_PTR), VALUE :: conn
                                CHARACTER(KIND=C_CHAR), DIMENSION(*), INTENT(IN) :: query
                        END FUNCTION

                        ! PGresult *PQexecParams(PGconn *conn, const char *command, int nParams,
                        !     const Oid *paramTypes, const char *const *paramValues,
                        !     const int *paramLengths, const int *paramFormats, int resultFormat)
                        TYPE(C_PTR) FUNCTION PQexecParams(conn, command, n_params, types, values, lengths, formats, result_format) BIND(C, NAME="PQexecParams")
                                IMPORT :: C_PTR, C_INT, C_CHAR
                                TYPE(C_PTR), VALUE :: conn, types, lengths, formats
                                CHARACTER(KIND=C_CHAR), DIMENSION(*), INTENT(IN) :: command
                                INTEGER(C_INT), VALUE :: n_params, result_format
                                TYPE(C_PTR), DIMENSION(*), INTENT(IN) :: values   ! o "const char *const *"
                        END FUNCTION
                        
                        INTEGER(C_INT) FUNCTION PQresultStatus(pg_result) BIND(C, NAME="PQresultStatus")
                                IMPORT :: C_INT, C_PTR
                                TYPE(C_PTR), VALUE :: pg_result
                        END FUNCTION

                        INTEGER(C_INT) FUNCTION PQntuples(pg_result) BIND(C, NAME="PQntuples")
                                IMPORT :: C_INT, C_PTR
                                TYPE(C_PTR), VALUE :: pg_result
                        END FUNCTION

                        TYPE(C_PTR) FUNCTION PQgetvalue(pg_result, row, col) BIND(C, NAME="PQgetvalue")
                                IMPORT :: C_PTR, C_INT
                                TYPE(C_PTR), VALUE :: pg_result
                                INTEGER(C_INT), VALUE :: row, col
                        END FUNCTION

                        INTEGER(C_INT) FUNCTION PQgetlength(pg_result, row, col) BIND(C, NAME="PQgetlength")
                                IMPORT :: C_INT, C_PTR
                                TYPE(C_PTR), VALUE :: pg_result
                                INTEGER(C_INT), VALUE :: row, col
                        END FUNCTION

                        TYPE(C_PTR) FUNCTION PQresultErrorField(pg_result, field_code) BIND(C, NAME="PQresultErrorField")
                                IMPORT :: C_PTR, C_INT
                                TYPE(C_PTR), VALUE :: pg_result
                                INTEGER(C_INT), VALUE :: field_code
                        END FUNCTION

                        TYPE(C_PTR) FUNCTION PQerrorMessage(conn) BIND(C, NAME="PQerrorMessage")
                                IMPORT :: C_PTR
                                TYPE(C_PTR), VALUE :: conn
                        END FUNCTION

                        SUBROUTINE PQclear(pg_result) BIND(C, NAME="PQclear")
                                IMPORT :: C_PTR
                                TYPE(C_PTR), VALUE :: pg_result
                        END SUBROUTINE
                END INTERFACE

        ! Códigos do run_sql 
        INTEGER, PARAMETER, PUBLIC :: SQL_OK        =  0
        INTEGER, PARAMETER, PUBLIC :: SQL_NO_ROWS   = -1
        INTEGER, PARAMETER, PUBLIC :: SQL_BAD_INPUT = -2
        INTEGER, PARAMETER, PUBLIC :: SQL_FAILED    = -3

        PUBLIC :: start_database, run_sql

CONTAINS

        INTEGER FUNCTION start_database(url) RESULT(res)
                CHARACTER(LEN=*), INTENT(IN) :: url

                INTEGER :: attempt, unused

                DO attempt=1, 30
                        connection = PQconnectdb(string_to_c(url))
                        IF (PQstatus(connection) == CONNECTION_OK) THEN
                                CALL PQclear(PQexec(connection, string_to_c("SET client_min_messages TO warning")))
                                res = 0
                                RETURN
                        END IF
                        CALL PQfinish(connection)
                        unused = sleep_seconds(1_C_INT)
                END DO
                res = -1

        END FUNCTION

         INTEGER FUNCTION run_sql(sql, answer, param1, param2) RESULT(res)
                CHARACTER(LEN=*), INTENT(IN) :: sql
                CHARACTER(LEN=:), ALLOCATABLE, INTENT(OUT) :: answer
                CHARACTER(LEN=*), INTENT(IN), OPTIONAL :: param1, param2

                ! Tinha que manter as params vivas
                CHARACTER(KIND=C_CHAR, LEN=:), ALLOCATABLE, TARGET :: c_param1, c_param2
                CHARACTER(LEN=:), ALLOCATABLE :: sql_state, error_text
                TYPE(C_PTR) :: param_pointers(2), pg_result
                INTEGER(C_INT) :: param_count

                param_count = 0
                param_pointers = C_NULL_PTR
                IF (PRESENT(param1)) THEN
                        c_param1 = string_to_c(param1)
                        param_pointers(1) = C_LOC(c_param1)
                        param_count = 1
                END IF
                IF (PRESENT(param2)) THEN
                        c_param2 = string_to_c(param2)
                        param_pointers(2) = C_LOC(c_param2)
                        param_count = 2
                END IF

                IF (PQstatus(connection) /= CONNECTION_OK) CALL PQreset(connection)
                pg_result = PQexecParams(connection, string_to_c(sql), param_count, &
                                         C_NULL_PTR, param_pointers, C_NULL_PTR, C_NULL_PTR, 0_C_INT)

                answer = ""
                SELECT CASE (PQresultStatus(pg_result))
                CASE (PGRES_TUPLES_OK)
                        IF (PQntuples(pg_result) == 0) THEN
                                res = SQL_NO_ROWS
                        ELSE
                                answer = c_to_string(PQgetvalue(pg_result, 0_C_INT, 0_C_INT), INT(PQgetlength(pg_result, 0_C_INT, 0_C_INT)))
                                res = SQL_OK
                        END IF
                CASE (PGRES_COMMAND_OK)
                        res = SQL_OK
                CASE DEFAULT
                        ! 22 é dado inválido
                        ! 23 é campo obrigatório faltando.
                        res = SQL_FAILED
                        sql_state = c_to_string(PQresultErrorField(pg_result, PG_DIAG_SQLSTATE))
                        IF (LEN(sql_state) >= 2) THEN
                                IF (sql_state(1:2) == "22" .OR. sql_state(1:2) == "23") res = SQL_BAD_INPUT
                        END IF
                        IF (res == SQL_FAILED) THEN
                                error_text = c_to_string(PQerrorMessage(connection))
                                WRITE(ERROR_UNIT, '(A)') "postgres: " // TRIM(ADJUSTL(error_text))
                        END IF
                END SELECT

                CALL PQclear(pg_result) ! Cadê o garbage collector?

        END FUNCTION

END MODULE m_postgres
