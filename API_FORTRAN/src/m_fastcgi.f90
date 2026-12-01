MODULE m_fastcgi
        USE m_c_bridge

        IMPLICIT NONE

        PUBLIC

        ! Parâmetros da requisição
        TYPE(C_PTR) :: request_in = C_NULL_PTR 
        TYPE(C_PTR) :: response_out = C_NULL_PTR 
        TYPE(C_PTR) :: error_out = C_NULL_PTR 
        TYPE(C_PTR) :: request_vars = C_NULL_PTR 
       
        INTERFACE
                 ! -> int FCGX_Init(void)
                INTEGER(C_INT) FUNCTION FCGX_Init() BIND(C, NAME="FCGX_Init")
                        IMPORT :: C_INT
                END FUNCTION

                ! -> int FCGX_OpenSocket(const char *path, int backlog)
                INTEGER(C_INT) FUNCTION FCGX_OpenSocket(path, backlog) BIND(C, NAME="FCGX_OpenSocket")
                        IMPORT :: C_INT, C_CHAR
                        CHARACTER(KIND=C_CHAR), DIMENSION(*), INTENT(IN) :: path
                        INTEGER(C_INT), VALUE :: backlog
                END FUNCTION

                ! -> int FCGX_Accept(FCGX_Stream **in, **out, **err, FCGX_ParamArray *envp)
                INTEGER(C_INT) FUNCTION FCGX_Accept(stream_in, stream_out, stream_err, vars) BIND(C, NAME="FCGX_Accept")
                        IMPORT :: C_INT, C_PTR
                        TYPE(C_PTR), INTENT(OUT) :: stream_in, stream_out, stream_err, vars
                END FUNCTION

                ! -> char *FCGX_GetParam(const char *name, FCGX_ParamArray envp)
                TYPE(C_PTR) FUNCTION FCGX_GetParam(var_name, vars) BIND(C, NAME="FCGX_GetParam")
                        IMPORT :: C_PTR, C_CHAR
                        CHARACTER(KIND=C_CHAR), DIMENSION(*), INTENT(IN) :: var_name
                        TYPE(C_PTR), VALUE :: vars
                END FUNCTION

                ! int FCGX_PutStr(const char *str, int n, FCGX_Stream *stream)
                INTEGER(C_INT) FUNCTION FCGX_PutStr(text, length, stream) BIND(C, NAME="FCGX_PutStr")
                        IMPORT :: C_INT, C_CHAR, C_PTR
                        CHARACTER(KIND=C_CHAR), DIMENSION(*), INTENT(IN) :: text
                        INTEGER(C_INT), VALUE :: length
                        TYPE(C_PTR), VALUE :: stream
                END FUNCTION
                
                ! int FCGX_GetStr(char *str, int n, FCGX_Stream *stream)
                INTEGER(C_INT) FUNCTION FCGX_GetStr(text, length, stream) BIND(C, NAME="FCGX_GetStr")
                        IMPORT :: C_INT, C_CHAR, C_PTR
                        CHARACTER(KIND=C_CHAR), DIMENSION(*), INTENT(OUT) :: text
                        INTEGER(C_INT), VALUE :: length
                        TYPE(C_PTR), VALUE :: stream
                END FUNCTION
        END INTERFACE

CONTAINS
        INTEGER FUNCTION start_fastcgi(workers) result(res)
                INTEGER, INTENT(IN) :: workers

                INTEGER(C_INT) :: socket_fd
                INTEGER :: i

                res = -1
                IF (FCGX_Init() /= 0) RETURN
                
                socket_fd = FCGX_OpenSocket(string_to_c(":9000"), 1024_C_INT)

                IF (socket_fd < 0) RETURN
                
                !!! FCGX_Accept sempre escuta no fd 0.
                ! dup2 serve pro fd 0 passar a ser o socket.
                IF (dup2(socket_fd, 0_C_INT) < 0) RETURN

                DO i=2, workers
                        IF (fork() == 0) EXIT
                END DO
                res = 0
        END FUNCTION

        LOGICAL FUNCTION wait_next_request() RESULT(res)

                res = FCGX_Accept(request_in, response_out, error_out, request_vars) >= 0

        END FUNCTION

END MODULE m_fastcgi
