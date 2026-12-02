package upf.br.users.services;

import java.util.List;
import java.util.Optional;

import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.context.annotation.Bean;
import org.springframework.stereotype.Service;

import lombok.RequiredArgsConstructor;
import upf.br.users.model.User;
import upf.br.users.repository.UserRepository;

@Service
@RequiredArgsConstructor
public class UserService {

    private final UserRepository repo;
    private final PasswordEncoder encoder;

    @Bean
    public User register (User user) {
        user.setId(null); // o id é sempre gerado pelo banco
        user.setPassword(encoder.encode(user.getPassword()));
        return repo.save(user);
    }

    public List<User> findAll () {
        return repo.findAll();
    }

    public Optional<User> findById (Long idUser) {
        return repo.findById(idUser);
    }

    // Atualiza só os campos enviados no JSON. Vazio se o usuário não existir.
    public Optional<User> update (Long id, User data) {
        return repo.findById(id).map(user -> {
            if (data.getName() != null) user.setName(data.getName());
            if (data.getEmail() != null) user.setEmail(data.getEmail());
            if (data.getUser() != null) user.setUser(data.getUser());
            if (data.getPassword() != null) user.setPassword(encoder.encode(data.getPassword()));
            return repo.save(user);
        });
    }

    // false se o usuário não existir.
    public boolean delete (Long id) {
        if (!repo.existsById(id)) {
            return false;
        }
        repo.deleteById(id);
        return true;
    }

}
