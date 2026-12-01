MODULE m_c_bridge
        USE, INTRINSIC :: ISO_C_BINDING

        IMPLICIT NONE

        PUBLIC

        INTERFACE
                ! Binda - size_t strlen(const char *s)
                INTEGER(C_SIZE_T) FUNCTION strlen(c_text) BIND(C, NAME="strlen")
                        IMPORT :: C_SIZE_T, C_PTR
                        TYPE(C_PTR), VALUE :: c_text ! Manda o valor de c_text (array em c) pra strlen
                END FUNCTION 
                ! Binda -  int dup2(int oldfd, int newfd)
                INTEGER(C_INT) FUNCTION dup2(old_fd, new_fd) BIND(C, NAME="dup2")
                        IMPORT :: C_INT
                        INTEGER(C_INT), VALUE :: old_fd, new_fd
                END FUNCTION

                ! Binda - pid_t fork(void)
                INTEGER(C_INT) FUNCTION fork() BIND(C, NAME="fork")
                        IMPORT :: C_INT
                END FUNCTION

                ! Binda - unsigned int sleep(unsigned int seconds)
                INTEGER(C_INT) FUNCTION sleep_seconds(seconds) BIND(C, NAME="sleep")
                        IMPORT :: C_INT
                        INTEGER(C_INT), VALUE :: seconds
                END FUNCTION
        END INTERFACE

CONTAINS

        ! Tem que botar terminador nulo no final
        PURE FUNCTION string_to_c(text) result (res)
                CHARACTER(LEN=*), INTENT(IN)  :: text
                CHARACTER(LEN=:), ALLOCATABLE :: res

                res = text // C_NULL_CHAR
        END FUNCTION 

        
        FUNCTION c_to_string(c_text, length) RESULT(res)
                TYPE(C_PTR), INTENT(IN) :: c_text
                INTEGER, INTENT(IN), OPTIONAL :: length
                CHARACTER(LEN=:), ALLOCATABLE :: res

                CHARACTER(KIND=C_CHAR), POINTER :: chars(:)
                INTEGER :: n, i

                res = ""
                
                IF (.NOT. C_ASSOCIATED(c_text)) RETURN

                IF (PRESENT(length)) THEN
                        n = length
                ELSE
                        n = INT(strlen(c_text))
                END IF
                IF (n == 0) RETURN

                CALL C_F_POINTER(c_text, chars, [n])
                
                res = REPEAT(" ", n)
                
                DO i=1, n
                        res(i:i) = chars(i)
                END DO

        END FUNCTION

END module

