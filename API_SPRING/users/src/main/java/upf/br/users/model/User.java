package upf.br.users.model;

import com.fasterxml.jackson.annotation.JsonProperty;

import lombok.Data;
import jakarta.persistence.*;

@Data
@Entity
@Table(name = "users")
public class User {

    @Id
    @GeneratedValue(strategy =  GenerationType.SEQUENCE)
    private Long id;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false, unique = true)
    private String email;

    // "user" é palavra reservada no PostgreSQL, por isso o nome da coluna vai entre aspas.
    @Column(name = "\"user\"", nullable = false, unique = true)
    private String user;

    // Recebe a senha no JSON de entrada, mas nunca devolve o hash nas respostas.
    @JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
    @Column(nullable = false)
    private String password;
}
