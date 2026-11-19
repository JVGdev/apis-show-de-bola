package upf.br.users.model;

import lombok.Data;
import jakarta.persistence.*;

@Data
@Entity
@Table(name = "users")
public class User {

    @Id
    @GeneratedValue(strategy =  GenerationType.SEQUENCE)
    private Long id;

    private String nome;

    private String email;

    @Column(unique = true)
    private String username;

    private String password;
}
