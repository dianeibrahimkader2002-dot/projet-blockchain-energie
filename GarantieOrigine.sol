// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract GarantieOrigine {
    struct Certificat {
        uint256 id;
        address producteur;
        uint256 kwh;
        string source;
        string localisation;
        uint256 timestamp;
        bool estConsomme;
        address consommateur;
    }

    Certificat[] public certificats;

    event CertificatEmis(uint256 indexed id, address indexed producteur, uint256 kwh, string source);
    event CertificatConsomme(uint256 indexed id, address indexed consommateur);

    function emettreCertificat(
        address _producteur,
        uint256 _kwh,
        string memory _source,
        string memory _localisation
    ) public returns (uint256) {
        require(_kwh > 0, "La production doit etre superieure a 0");

        uint256 id = certificats.length;
        certificats.push(Certificat({
            id: id,
            producteur: _producteur,
            kwh: _kwh,
            source: _source,
            localisation: _localisation,
            timestamp: block.timestamp,
            estConsomme: false,
            consommateur: address(0)
        }));

        emit CertificatEmis(id, _producteur, _kwh, _source);
        return id;
    }

    function consommerCertificat(uint256 _id, address _consommateur) public {
        require(_id < certificats.length, "Certificat inexistant");
        Certificat storage cert = certificats[_id];
        require(!cert.estConsomme, "FRAUDE DETECTEE : Ce certificat a deja ete consomme !");

        cert.estConsomme = true;
        cert.consommateur = _consommateur;

        emit CertificatConsomme(_id, _consommateur);
    }

    function nombreCertificats() public view returns (uint256) {
        return certificats.length;
    }

    function obtenirCertificat(uint256 _id) public view returns (
        uint256 id,
        address producteur,
        uint256 kwh,
        string memory source,
        string memory localisation,
        uint256 timestamp,
        bool estConsomme,
        address consommateur
    ) {
        require(_id < certificats.length, "Certificat inexistant");
        Certificat memory c = certificats[_id];
        return (c.id, c.producteur, c.kwh, c.source, c.localisation, c.timestamp, c.estConsomme, c.consommateur);
    }
}