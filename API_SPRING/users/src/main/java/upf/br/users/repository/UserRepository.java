package upf.br.users.repository;

import org.springframework.data.jpa.repository.JpaRepository;

import upf.br.users.model.User;

public interface UserRepository extends JpaRepository <User, Long> {

}
