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

    private String name;

    private String email;

    // "user" é palavra reservada no PostgreSQL, por isso o nome da coluna vai entre aspas.
    @Column(name = "\"user\"", unique = true)
    private String user;

    private String password;
}
