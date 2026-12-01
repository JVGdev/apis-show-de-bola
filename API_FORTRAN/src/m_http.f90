MODULE m_http
        USE m_c_bridge
        USE m_fastcgi

        IMPLICIT NONE

        PRIVATE
                CHARACTER(LEN=*), PARAMETER :: NEWLINE = ACHAR(13) // ACHAR(10)   ! "\r\n"
                INTEGER, PARAMETER :: MAX_BODY_SIZE = 65536
        PUBLIC :: get_request_var, get_request_body, send_response

CONTAINS

        FUNCTION get_request_var(var_name) RESULT(res)
                CHARACTER(LEN=*), INTENT(IN) :: var_name
                CHARACTER(LEN=:), ALLOCATABLE :: res

                res = c_to_string(FCGX_GetParam(string_to_c(var_name), request_vars))

        END FUNCTION

        FUNCTION get_request_body() RESULT(res)
                CHARACTER(LEN=:), ALLOCATABLE :: res

                CHARACTER(LEN=:), ALLOCATABLE :: length_text
                INTEGER :: length, received, ios

                length = 0
                length_text = get_request_var("CONTENT_LENGTH")
                IF (LEN(length_text) > 0) THEN
                        READ(length_text, *, IOSTAT=ios) length
                        IF (ios /= 0) length = 0
                END IF
                length = MAX(0, MIN(length, MAX_BODY_SIZE))

                res = REPEAT(" ", length)
                IF (length > 0) THEN
                        received = FCGX_GetStr(res, INT(length, C_INT), request_in)
                        res = res(1:MAX(received, 0))
                END IF

        END FUNCTION

        SUBROUTINE send_response(status, body)
                INTEGER, INTENT(IN) :: status
                CHARACTER(LEN=*), INTENT(IN) :: body

                CHARACTER(LEN=:), ALLOCATABLE :: header
                CHARACTER(LEN=3) :: status_text
                INTEGER :: unused

                WRITE(status_text, '(I3)') status
                header = "Status: " // status_text // NEWLINE // "Content-Type: application/json" // NEWLINE // NEWLINE

                unused = FCGX_PutStr(header, INT(LEN(header), C_INT), response_out)
                IF (LEN(body) > 0) unused = FCGX_PutStr(body, INT(LEN(body), C_INT), response_out)

        END SUBROUTINE

END MODULE m_http
