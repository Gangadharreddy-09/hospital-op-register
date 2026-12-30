// SPDX-License-Identifier: MIT
pragma solidity ^0.9.0;

contract HospitalRegistration {
    address public immutable administrator;

    struct Appointment {
        bytes32 verificationHash;
        uint64 registeredAt;
    }

    mapping(uint256 => Appointment) private appointments;

    event AppointmentRegistered(
        uint256 indexed appointmentId,
        bytes32 indexed verificationHash,
        uint64 registeredAt
    );

    modifier onlyAdministrator() {
        require(msg.sender == administrator, "Only administrator");
        _;
    }

    constructor() {
        administrator = msg.sender;
    }

    function registerAppointment(
        uint256 appointmentId,
        bytes32 verificationHash
    ) external onlyAdministrator {
        require(appointmentId != 0, "Invalid appointment ID");
        require(verificationHash != bytes32(0), "Invalid verification hash");
        require(
            appointments[appointmentId].registeredAt == 0,
            "Appointment already registered"
        );

        uint64 registeredAt = uint64(block.timestamp);
        appointments[appointmentId] = Appointment({
            verificationHash: verificationHash,
            registeredAt: registeredAt
        });

        emit AppointmentRegistered(
            appointmentId,
            verificationHash,
            registeredAt
        );
    }

    function verifyAppointment(
        uint256 appointmentId,
        bytes32 verificationHash
    ) external view returns (bool) {
        Appointment storage appointment = appointments[appointmentId];
        return
            appointment.registeredAt != 0 &&
            appointment.verificationHash == verificationHash;
    }

    function getAppointment(
        uint256 appointmentId
    ) external view returns (bytes32 verificationHash, uint64 registeredAt) {
        Appointment storage appointment = appointments[appointmentId];
        require(appointment.registeredAt != 0, "Appointment not found");

        return (appointment.verificationHash, appointment.registeredAt);
    }
}