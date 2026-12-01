PROGRAM api
        USE m_fastcgi
        USE m_postgres
        USE m_http
        USE m_users

        IMPLICIT NONE

        CHARACTER(LEN=512) :: database_url
        CHARACTER(LEN=16)  :: workers_text
        INTEGER :: workers, ios

        CALL GET_ENVIRONMENT_VARIABLE("DATABASE_URL", database_url)
        CALL GET_ENVIRONMENT_VARIABLE("WORKERS", workers_text)
        workers = 1
        READ(workers_text, *, IOSTAT=ios) workers
        IF (ios /= 0 .OR. workers < 1) workers = 1

        IF (start_fastcgi(workers) /= 0) ERROR STOP "fastcgi: falha ao abrir a porta 9000"
        IF (start_database(TRIM(database_url)) /= 0) ERROR STOP "postgres: falha ao conectar"
        CALL start_users_table()

        DO WHILE (wait_next_request())
                CALL handle_request(get_request_var("REQUEST_METHOD"), get_request_var("DOCUMENT_URI"))
        END DO

CONTAINS

        SUBROUTINE handle_request(method, uri)
                CHARACTER(LEN=*), INTENT(IN) :: method, uri

                CHARACTER(LEN=:), ALLOCATABLE :: path, id

                path = uri
                ! Tira a bingolinha da rota - /users/ <-
                IF (LEN(path) > 1) THEN
                        IF (path(LEN(path):) == "/") path = path(1:LEN(path) - 1)
                END IF

                IF (path == "/users") THEN
                        SELECT CASE (method)
                        CASE ("GET")
                                CALL get_all_users()
                        CASE ("POST")
                                CALL create_user(get_request_body())
                        CASE DEFAULT
                                CALL send_response(405, '{"error":"method not allowed"}')
                        END SELECT

                ELSE IF (check_user_path(path)) THEN
                        id = path(8:)
                        SELECT CASE (method)
                        CASE ("GET")
                                CALL get_user(id)
                        CASE ("PUT")
                                CALL update_user(id, get_request_body())
                        CASE ("DELETE")
                                CALL delete_user(id)
                        CASE DEFAULT
                                CALL send_response(405, '{"error":"method not allowed"}')
                        END SELECT

                ELSE
                        CALL send_response(404, '{"error":"not found"}')
                END IF

        END SUBROUTINE

        LOGICAL FUNCTION check_user_path(path) RESULT(res)
                CHARACTER(LEN=*), INTENT(IN) :: path

                res = .FALSE.
                IF (LEN(path) < 8 .OR. LEN(path) > 16) RETURN
                IF (path(1:7) /= "/users/") RETURN
                res = VERIFY(path(8:), "0123456789") == 0

        END FUNCTION

END PROGRAM api
