FC = gfortran
FFLAGS = -O2 -Wall -Wno-tabs -ffree-line-length-none  -Jbuild

SRCS = src/m_c_bridge.f90 \
       src/m_fastcgi.f90 \
       src/m_postgres.f90 \
       src/m_http.f90 \
       src/m_users.f90 \
       src/api.f90

api: $(SRCS)
	mkdir -p build
	$(FC) $(FFLAGS) $(SRCS) -lfcgi -lpq -o api

clean:
	rm -rf build api
