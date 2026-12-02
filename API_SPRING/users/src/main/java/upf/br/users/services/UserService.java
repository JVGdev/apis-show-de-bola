package upf.br.users.services;

import java.util.List;
import java.util.Optional;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.context.annotation.Bean;
import org.springframework.stereotype.Service;

import lombok.RequiredArgsConstructor;
import upf.br.users.model.User;
import upf.br.users.repository.UserRepository;

@Service
@RequiredArgsConstructor
public class UserService {

    @Autowired
    private final UserRepository repo;
    private final PasswordEncoder encoder;

    @Bean
    public User register (User user) {
        user.setPassword(encoder.encode(user.getPassword()));
        return repo.save(user);
    }

    public List<User> findAll () {
        return repo.findAll();
    }

    public Optional<User> findById (Long idUser) {
        return repo.findById(idUser);
    }

    public User update (User user) {
        return repo.save(user);
    }

    public void delete (Long id) {
        repo.deleteById(id);
    }

}
