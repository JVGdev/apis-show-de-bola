MODULE m_users
        USE m_postgres
        USE m_http

        IMPLICIT NONE

        PRIVATE
                CHARACTER(LEN=*), PARAMETER :: USER_AS_JSON = "json_build_object('id',u.id,'name',u.name,'email',u.email,'user',u.""user"")"

                CHARACTER(LEN=:), ALLOCATABLE :: answer
        PUBLIC :: start_users_table, get_all_users, get_user, create_user, update_user, delete_user

CONTAINS

        INTEGER FUNCTION ask_database(sql, param1, param2) RESULT(res)
                CHARACTER(LEN=*), INTENT(IN) :: sql
                CHARACTER(LEN=*), INTENT(IN), OPTIONAL :: param1, param2

                res = run_sql(sql, answer, param1, param2)

        END FUNCTION

        SUBROUTINE send_sql_answer(sql_code, success_status)
                INTEGER, INTENT(IN) :: sql_code, success_status

                SELECT CASE (sql_code)
                CASE (SQL_OK)
                        CALL send_response(success_status, answer)
                CASE (SQL_NO_ROWS)
                        CALL send_response(404, '{"error":"user not found"}')
                CASE (SQL_BAD_INPUT)
                        CALL send_response(400, '{"error":"invalid body"}')
                CASE DEFAULT
                        CALL send_response(500, '{"error":"database error"}')
                END SELECT

        END SUBROUTINE

        SUBROUTINE start_users_table()
                INTEGER :: sql_code

                sql_code = ask_database("SELECT pg_advisory_lock(31415)")
                sql_code = ask_database("CREATE SCHEMA IF NOT EXISTS fortran")
                sql_code = ask_database("CREATE TABLE IF NOT EXISTS fortran.users (id serial PRIMARY KEY, name text NOT NULL, email text NOT NULL, ""user"" text NOT NULL, password text NOT NULL)")
                IF (sql_code /= SQL_OK) ERROR STOP "start_users_table: falha ao criar a table"
                sql_code = ask_database("SELECT pg_advisory_unlock(31415)")

        END SUBROUTINE

        ! Agora começa a marabilha!!!
        ! GET /users
        SUBROUTINE get_all_users()

                CALL send_sql_answer(ask_database( &
                        "SELECT coalesce(json_agg(" // USER_AS_JSON // " ORDER BY u.id), '[]') FROM fortran.users u"), 200)

        END SUBROUTINE

        ! GET /users/{id}
        SUBROUTINE get_user(id)
                CHARACTER(LEN=*), INTENT(IN) :: id

                CALL send_sql_answer(ask_database("SELECT " // USER_AS_JSON // " FROM fortran.users u WHERE u.id = $1::int", id), 200)

        END SUBROUTINE

        ! POST /users
        SUBROUTINE create_user(body)
                CHARACTER(LEN=*), INTENT(IN) :: body

                CALL send_sql_answer(ask_database("INSERT INTO fortran.users AS u (name, email, ""user"", password) SELECT j.name, j.email, j.""user"", j.password FROM json_populate_record(null::fortran.users, $1::json) j RETURNING " // USER_AS_JSON, body), 201)

        END SUBROUTINE

        ! PUT /users/{id}
        SUBROUTINE update_user(id, body)
                CHARACTER(LEN=*), INTENT(IN) :: id, body

                CALL send_sql_answer(ask_database( &
                        "UPDATE fortran.users u SET name = j.name, email = j.email, ""user"" = j.""user"", password = j.password FROM json_populate_record(null::fortran.users, $2::json) j WHERE u.id = $1::int RETURNING " // USER_AS_JSON, id, body), 200)

        END SUBROUTINE

        ! DELETE /users/{id}
        SUBROUTINE delete_user(id)
                CHARACTER(LEN=*), INTENT(IN) :: id

                INTEGER :: sql_code

                sql_code = ask_database("DELETE FROM fortran.users u WHERE u.id = $1::int RETURNING u.id", id)
                IF (sql_code == SQL_OK) THEN
                        CALL send_response(204, "")
                ELSE
                        CALL send_sql_answer(sql_code, 204)
                END IF

        END SUBROUTINE

END MODULE m_users
