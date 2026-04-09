**SOFTWARE REQUIREMENTS SPECIFICATION**

**National Fuel Distribution Management System**

(NFDMS)

|                    |                    |
| ------------------ | ------------------ |
| **Document ID**    | NFDMS-SRS-2026-001 |
| **Version**        | 1.0                |
| **Date**           | April 1, 2026      |
| **Status**         | Draft              |
| **Classification** | Confidential       |
| **Prepared For**   | MoICE              |
| **Prepared By**    | DSD Group          |

# Document Revision History

|             |            |            |                               |
| ----------- | ---------- | ---------- | ----------------------------- |
| **Version** | **Date**   | **Author** | **Description**               |
| 1.0         | 2026-04-01 | DSD team   | Initial SRS document creation |
| \--         | \--        | \--        | Reserved for future revisions |

# Table of Contents

# 1\. Introduction

## 1.1 Purpose

This Software Requirements Specification (SRS) document provides a comprehensive description of the National Fuel Distribution Management System (NFDMS). It details the functional and non-functional requirements for the development of a QR code-based fuel distribution management platform designed to regulate, monitor, and control fuel distribution across the nation during periods of fuel scarcity, partial distribution, or total disruption.

This document is intended for use by the development team, project stakeholders, quality assurance teams, and regulatory authorities involved in the implementation of the system.

## 1.2 Scope

The NFDMS is a web-based fuel distribution management platform with a mobile-friendly (responsive) user interface that enables:

  - QR code generation for vehicle owners without requiring authentication

<!-- end list -->

  - Fuel quota management based on vehicle categories with configurable master tables

  - Real-time tracking of fuel consumption and remaining quotas

  - Flagging of vehicles exceeding their allocated fuel quota

  - Role-based access control for fuel distributors, administrators, and monitoring personnel

  - Depot-level fuel distribution tracking and management

  - Misuse detection through cross-referencing refueling locations and timestamps

  - Crisis management with configurable distribution policies for total and partial disruptions

  - Strategic monitoring dashboards for fuel reserve and distribution analytics

The system does not cover fuel pricing, payment processing, or fuel procurement logistics.

## 1.3 Definitions, Acronyms, and Abbreviations

|                      |                                                                            |
| -------------------- | -------------------------------------------------------------------------- |
| **Term**             | **Definition**                                                             |
| NFDMS                | National Fuel Distribution Management System                               |
| QR Code              | Quick Response Code — a two-dimensional barcode encoding vehicle data      |
| Quota                | The maximum fuel allocation for a vehicle within a defined period (weekly) |
| Depot                | A fuel distribution station or filling station registered in the system    |
| Distributor          | A fuel station operator authorized to dispense fuel                        |
| Flagging             | System alert when a vehicle exceeds quota or shows suspicious activity     |
| Total Disruption     | Complete fuel supply interruption requiring emergency distribution         |
| Partial Distribution | Limited fuel supply requiring restricted distribution rules                |
| NIC                  | National Identity Card                                                     |
| RBAC                 | Role-Based Access Control                                                  |
| SRS                  | Software Requirements Specification                                        |
| API                  | Application Programming Interface                                          |

## 1.4 References

  - IEEE 830-1998: Recommended Practice for Software Requirements Specifications

  - Sri Lanka National Fuel Pass System (fuelpass.gov.lk) — Reference Implementation

  - Ministry of Energy Fuel Distribution Guidelines, 2026

  - ISO/IEC 18004:2015 — QR Code Standard

  - OWASP Security Guidelines for Web Applications

## 1.5 Overview

The remainder of this document is organized as follows: Section 2 provides the overall system description including product perspective, user classes, and constraints. Section 3 details all functional requirements organized by module. Section 4 specifies non-functional requirements. Section 5 describes the system architecture and data flow. Section 6 covers the data model. Section 7 defines the API specifications. Section 8 addresses security requirements. Section 9 outlines acceptance criteria.

# 2\. Overall Description

## 2.1 Product Perspective

The NFDMS is a fully standalone system designed to manage the national fuel distribution infrastructure. In the initial phase it does NOT integrate with any external system (no national vehicle registry, no SMS gateway, no receipt printer). All vehicle details entered during QR code generation are accepted as provided by the user. The system operates across three primary interfaces:

  - Public Interface (Client/Vehicle Owner): QR code generation, quota viewing, and refueling history without requiring login

  - Distributor Interface: Authenticated portal for scanning QR codes, processing refueling, and tracking depot-level operations

  - Administration and Monitoring Interface: Role-based management portal for system configuration, user management, and strategic monitoring

## 2.2 Product Functions

The system provides the following high-level functions:

|                 |                            |                                                                            |
| --------------- | -------------------------- | -------------------------------------------------------------------------- |
| **Function ID** | **Function Name**          | **Description**                                                            |
| F-001           | QR Code Generation         | Generate unique QR codes containing vehicle details for fuel authorization |
| F-002           | Quota Management           | Configure and enforce fuel quotas per vehicle category                     |
| F-003           | Refueling Processing       | Scan QR code, validate quota, process fuel dispensing                      |
| F-004           | Flagging System            | Detect and flag over-quota vehicles and suspicious patterns                |
| F-005           | Master Table Configuration | Manage vehicle categories, quotas, and distribution policies               |
| F-006           | Depot Management           | Track fuel distribution per depot location                                 |
| F-007           | User Role Management       | RBAC with Super Admin, Admin, Distributor, and Monitor roles               |
| F-008           | Crisis Management          | Configure distribution rules for total/partial disruption scenarios        |
| F-009           | Reporting and Analytics    | Generate reports on consumption, misuse, and reserves                      |
| F-010           | Misuse Detection           | Cross-reference location and timing data to detect quota misuse            |

## 2.3 User Classes and Characteristics

### 2.3.1 Vehicle Owner (Public User)

  - No login required for QR code generation

  - Can view balance quota, last refueling date, and refueling location history

  - Must provide vehicle registration number, Citizen ID No, and Vehicle Type

  - Expected technical proficiency: Basic smartphone or computer usage

### 2.3.2 Fuel Distributor (Depot Operator)

  - Requires authenticated login

  - Scans QR codes to retrieve vehicle details and remaining quota

  - Processes fuel dispensing and records transaction details

  - Can view depot-level reports and fuel stock information

### 2.3.3 Super Administrator

  - Highest system privilege level

  - Creates and manages Admin accounts for fuel distributor companies

  - Configures master tables for fuel quotas and vehicle categories

  - Manages crisis distribution policies

  - Access to all system reports and audit logs

### 2.3.4 Distributor Company Admin

  - Created by Super Admin

  - Manages distributor accounts for individual depots under their company

  - Views company-wide distribution reports

  - Manages depot registrations and configurations

### 2.3.5 Monitoring/Strategy User

  - Read-only access to dashboards and analytics

  - Monitors fuel distribution across all locations

  - Accesses fuel reserve status and crisis indicators

  - Works on strategic planning for fuel distribution optimization

## 2.4 Operating Environment

  - Server: Cloud-hosted with high availability (99.9% uptime target)

  - Client Web Interface: Modern browsers (Chrome 90+, Firefox 88+, Safari 14+, Edge 90+)

  - Distributor Interface: Same web application accessed through a modern browser on any device with a camera (desktop, laptop, tablet, or phone). No separate native mobile application is required.

  - Database: Relational database with support for high-throughput transactions

  - Network: HTTPS-only communication with TLS 1.3

## 2.5 Design and Implementation Constraints

  - QR code generation must work without user authentication

  - System must handle concurrent transactions from approximately 100 fuel depots across Bhutan

  - Fuel quota resets must occur weekly at a configurable day and time

  - All transactions must be logged for audit purposes with immutable records

  - System must comply with national data protection regulations

  - The solution is delivered as a single responsive web application. All user classes (vehicle owners, distributors, admins, monitoring users) access the system through a modern browser. The UI must be mobile-friendly (responsive design) but no separate native mobile application shall be built.

## 2.6 Assumptions and Dependencies

  - Vehicle registration data is entered by the user at the time of QR code generation; the initial phase does NOT depend on any external government registry or third-party database

  - Fuel depots have reliable internet connectivity

  - Distributor personnel have a device with a modern browser and a camera (any of: desktop with webcam, laptop, tablet, or smartphone)

  - Weekly quota cycle aligns with the national fuel supply schedule

# 3\. Functional Requirements

## 3.1 QR Code Generation Module

### 3.1.1 Description

This module allows vehicle owners to generate a unique QR code for their vehicle without requiring login or account creation. The QR code encodes vehicle identification data required during the refueling process.

### 3.1.2 Functional Requirements

|            |                                                                                                                                                        |              |
| ---------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------ |
| **Req ID** | **Requirement**                                                                                                                                        | **Priority** |
| FR-QR-001  | The system shall allow any user to generate a QR code by entering vehicle registration number, NIC/passport number, mobile number, and chassis number. | High         |
| FR-QR-002  | The system shall accept the vehicle details submitted by the user and generate the QR code without performing any external validation against a national vehicle registry or any other external system. (Initial phase: standalone — no third-party integration.) | High         |
| FR-QR-003  | The QR code shall encode: vehicle registration number, vehicle category, Drivers CID, fuel type, and a unique transaction token.                       | High         |
| FR-QR-004  | The system shall generate the QR code instantly upon successful submission of the form.                                                                | High         |
| FR-QR-005  | The system shall allow the user to download the QR code as a printable image (PNG/PDF).                                                                | High         |
| FR-QR-006  | The system shall display the QR code on-screen so that it can be presented from any device (including a phone or tablet) at fuel stations.             | Medium       |
| FR-QR-007  | The system shall allow regeneration of QR codes using an override feature when the registered mobile number changes.                                   | Medium       |
| FR-QR-008  | Each vehicle shall have only one active QR code at any time; generating a new one invalidates the previous.                                            | High         |
| FR-QR-009  | In Bhutan, the same vehicle registration number (for example BP-1-A0001) may be issued to multiple vehicle types – a Two‑Wheeler, a Private Car, a Medium Heavy Vehicle and a Heavy Vehicle can all simultaneously hold the registration number BP-1-A0001. The system shall therefore NOT treat the registration number alone as unique. During QR generation the user shall be required to select the Vehicle Type, and the registration number combined with the Vehicle Type shall together identify the vehicle. | High         |
| FR-QR-010  | The system shall generate and persist a Unique Vehicle ID for every vehicle, computed as the Vehicle Type Identifier (as defined in the Vehicle Type Master Table) concatenated with the registration number with all hyphens removed. Format: \<VehicleTypeIdentifier\>\<RegNoNoHyphens\>. Examples for registration number BP-1-A0001: Two‑Wheeler → TWBP1A0001, Private Car → PCBP1A0001, Medium Heavy Vehicle → MHVBP1A0001, Heavy Vehicle → HVBP1A0001. This Unique Vehicle ID shall be the primary key used by the QR Code Service, the Quota Service and the Transaction Service, and shall be embedded inside the generated QR code in addition to the human‑readable registration number. | High         |

## 3.2 Fuel Quota Management Module

### 3.2.1 Description

This module manages the allocation, tracking, and enforcement of fuel quotas for each registered vehicle based on its category. Quotas are configured via master tables and reset on a weekly cycle.

### 3.2.2 Functional Requirements

|            |                                                                                                                                                                                  |              |
| ---------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------ |
| **Req ID** | **Requirement**                                                                                                                                                                  | **Priority** |
| FR-QM-001  | The system shall assign a days based( configurable in master configuration table) fuel quota to each vehicle based on its category as defined in the master configuration table. | High         |
| FR-QM-002  | The system shall track remaining quota for each vehicle in real-time after every refueling transaction.                                                                          | High         |
| FR-QM-003  | The system shall prevent fuel dispensing when the remaining quota is zero or insufficient for the requested amount.                                                              | High         |
| FR-QM-004  | The system shall flag any vehicle that attempts to refuel beyond its allocated quota.                                                                                            | High         |
| FR-QM-005  | The system shall automatically reset quotas at a configurable days interval (default: midnight of particular quota period).                                                      | High         |
| FR-QM-006  | The system shall allow partial refueling up to the remaining quota amount.                                                                                                       | Medium       |
| FR-QM-007  | The system will not carry forward unused quota status (expire).                                                                                                                  | Low          |
| FR-QM-008  | The system shall support emergency quota overrides authorized by Super Admin during crisis situations.                                                                           | High         |
| FR-QM-009  | The Quota Service shall index every quota balance and quota transaction by the Unique Vehicle ID defined in FR-QR-010, so that the quota allocated, quota used and quota remaining for each vehicle can be retrieved in a single key‑based lookup, even when several vehicles of different types share the same registration number. | High         |
| FR-QM-010  | The fuel quota for every vehicle type shall be configurable through the Master Table (see Section 3.3). A quota value of zero (0) shall mean that vehicles of that type are not entitled to avail any fuel quota and the system shall block all dispensing attempts for those vehicles regardless of registration number. | High         |

## 3.3 Master Table Configuration Module

### 3.3.1 Description

This module enables Super Administrators to configure vehicle categories, fuel quota allocations, distribution policies, and crisis management rules through a centralized master table interface.

### 3.3.2 Default Vehicle Categories and Quotas

|                         |                       |               |                                          |                     |                              |
| ----------------------- | --------------------- | ------------- | ---------------------------------------- | ------------------- | ---------------------------- |
| **Vehicle Type**        | **Unique Identifier** | **Fuel Type** | **Quota (Litres) as per quota duration** | **Crisis: Partial** | **Crisis: Total Disruption** |
| Motorcycle / Scooter    | **TW**                | Petrol        | 5                                        | 3                   | Restricted                   |
| Motor Car               | **MC**                | Petrol/Diesel | 15                                       | 10                  | Restricted                   |
| Van                     | **VA**                | Diesel        | 40                                       | 25                  | Emergency Only               |
| Bus (Private)           | **BP**                | Diesel        | 60                                       | 40                  | Allowed                      |
| Bus (Public/SLTB)       | **BS**                | Diesel        | Unlimited                                | 80                  | Allowed                      |
| Motor Lorry             | **ML**                | Diesel        | 200                                      | 120                 | Allowed                      |
| Light Motor Lorry       | **LM**                | Diesel        | 100                                      | 60                  | Allowed                      |
| Prime Mover             | **PM**                | Diesel        | 250                                      | 150                 | Allowed                      |
| Ambulance               | **AM**                | Diesel/Petrol | Unlimited                                | Unlimited           | Allowed                      |
| Special Purpose Vehicle | **SP**                | Diesel        | 40                                       | 30                  | Allowed                      |
| Agricultural Vehicle    | **AV**                | Diesel        | 50                                       | 30                  | Allowed                      |
| Quadricycle             | **QU**                | Petrol        | 5                                        | 3                   | Restricted                   |

### 3.3.3 Functional Requirements

|            |                                                                                                                                                                                                                                                                                    |              |
| ---------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------ |
| **Req ID** | **Requirement**                                                                                                                                                                                                                                                                    | **Priority** |
| FR-MT-001  | The system shall provide a master table interface for configuring fuel quotas per vehicle category.                                                                                                                                                                                | High         |
| FR-MT-002  | The system shall allow Super Admin to add, modify, or deactivate vehicle categories.                                                                                                                                                                                               | High         |
| FR-MT-003  | The system shall expose a single, simplified Master Table CRUD where Super Admin can manually edit the common quota fields for each vehicle type. The notion of selecting Partial or Complete Disruption is removed; quota values are simply edited as needed in the Master Table. | High         |
| FR-MT-004  | The Master Table shall hold a single configurable quota value per vehicle type. Setting the quota to 0 shall mean the vehicle type is not allowed to avail any quota, replacing the previous Allowed / Restricted / Emergency Only classification.                                 | High         |
| FR-MT-005  | The Master Table CRUD shall expose only the common fields that need to be changed manually (Vehicle Type, Vehicle Type Initial, Fuel Type, Quota Litres, Active flag). There are no separate quota columns for Normal, Partial or Total Disruption modes.                          | High         |
| FR-MT-006  | The system shall maintain version history of all master table changes with timestamps and the user who made the change.                                                                                                                                                            | Medium       |
| FR-MT-007  | Changes to master table configuration shall take effect immediately or at a scheduled date/time.                                                                                                                                                                                   | Medium       |
| FR-MT-008  | The system shall support fuel type configurations (Petrol 92, Petrol 95, Auto Diesel, Super Diesel, Kerosene).                                                                                                                                                                     | High         |
| FR-MT-009  | The Master Table shall store one configurable quota value per Vehicle Type. The Super Admin shall be able to edit this value at any time through the Master Table CRUD. A value of 0 shall be a valid configuration meaning "not allowed to avail quota": the system shall reject any refuelling attempt for vehicles whose type has a quota of 0 and shall flag the attempt for review. | High         |

## 3.4 Client Interface (Vehicle Owner Portal)

### 3.4.1 Description

The client-facing portal allows vehicle owners to view their fuel quota status, refueling history, and detect potential misuse of their allocated quota, all without requiring login.

### 3.4.2 Functional Requirements

|            |                                                                                                                                                              |              |
| ---------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------ |
| **Req ID** | **Requirement**                                                                                                                                              | **Priority** |
| FR-CI-001  | The system shall display the remaining fuel quota balance for a vehicle upon entering the vehicle registration number and NIC.                               | High         |
| FR-CI-002  | The system shall display the date and time of the last quota usage.                                                                                          | High         |
| FR-CI-003  | The system shall display the depot/location name where the last refueling occurred.                                                                          | High         |
| FR-CI-004  | The system shall provide a refueling history report showing: date, time, depot name, location, litres dispensed, and remaining quota after each transaction. | High         |
| FR-CI-005  | The system shall highlight any suspicious refueling activity (e.g., refueling at geographically distant locations within a short time).                      | Medium       |
| FR-CI-006  | The system shall allow vehicle owners to raise a dispute if they suspect unauthorized use of their quota.                                                    | Medium       |
| FR-CI-007  | The system shall display the current applicable quota for the vehicle as configured in the Master Table.                                                     | High         |
|            |                                                                                                                                                              |              |

## 3.5 Fuel Distributor Interface

### 3.5.1 Description

The distributor interface is an authenticated portal used by fuel station operators to scan vehicle QR codes, verify quota eligibility, process refueling transactions, and manage depot-level operations.

### 3.5.2 Functional Requirements

|            |                                                                                                                                            |              |
| ---------- | ------------------------------------------------------------------------------------------------------------------------------------------ | ------------ |
| **Req ID** | **Requirement**                                                                                                                            | **Priority** |
| FR-DI-001  | The system shall require authenticated login for all distributor users.                                                                    | High         |
| FR-DI-002  | The system shall provide a QR code scanner interface accessible via the device camera.                                                     | High         |
| FR-DI-003  | Upon scanning a QR code, the system shall display: vehicle registration number, vehicle category, fuel type, remaining quota (litres)).    | High         |
| FR-DI-004  | The system shall display the remaining quota balance prominently before fuel is dispensed.                                                 | High         |
| FR-DI-005  | The system shall require the distributor to enter the exact litres dispensed for each transaction.                                         | High         |
| FR-DI-006  | The system shall prevent entering a dispensed amount exceeding the remaining quota.                                                        | High         |
| FR-DI-007  | The system shall flag and alert when a vehicle is attempting to refuel beyond quota limits.                                                | High         |
| FR-DI-008  | The system shall record the depot/location from which fuel is being dispensed for each transaction.                                        | High         |
| FR-DI-009  | The system shall record the completed refueling transaction in the database. No printed or digital receipt shall be generated and no SMS or other notification shall be sent to the vehicle owner in the initial phase. | Medium       |
| FR-DI-010  | The system shall provide depot-level daily and weekly reports showing total fuel dispensed, number of transactions, and flagged incidents. | Medium       |
| FR-DI-011  | The system shall support offline mode with local data caching and synchronization when connectivity is restored.                           | Low          |
| FR-DI-012  | The system shall validate QR code authenticity and detect tampered or forged QR codes.                                                     | High         |

## 3.6 Role-Based Access Control (RBAC) Module

### 3.6.1 Role Hierarchy

The system implements a hierarchical role-based access control structure:

|                   |                |                      |                                                                                                   |
| ----------------- | -------------- | -------------------- | ------------------------------------------------------------------------------------------------- |
| **Role**          | **Created By** | **Scope**            | **Key Permissions**                                                                               |
| Super Admin       | System         | National             | Full system access, create Admins, configure master tables, manage crisis modes, view all reports |
| Company Admin     | Super Admin    | Company-wide         | Create Distributor users for depots, manage company depot registrations, view company reports     |
| Depot Distributor | Company Admin  | Single Depot         | Scan QR codes, process refueling, view depot reports, record transactions                         |
| Monitoring User   | Super Admin    | National (Read-Only) | View dashboards, distribution analytics, reserve status, strategic reports                        |

### 3.6.2 Functional Requirements

|            |                                                                                                                                           |              |
| ---------- | ----------------------------------------------------------------------------------------------------------------------------------------- | ------------ |
| **Req ID** | **Requirement**                                                                                                                           | **Priority** |
| FR-RB-001  | The system shall implement role-based access control with four roles: Super Admin, Company Admin, Depot Distributor, and Monitoring User. | High         |
| FR-RB-002  | Super Admin shall be able to create, modify, deactivate, and delete Company Admin accounts.                                               | High         |
| FR-RB-003  | Company Admin shall be able to create, modify, deactivate, and delete Depot Distributor accounts under their company.                     | High         |
| FR-RB-004  | Super Admin shall be able to create Monitoring User accounts with read-only dashboard access.                                             | High         |
| FR-RB-005  | Each role shall only access features and data within its defined scope.                                                                   | High         |
| FR-RB-006  | The system shall maintain an audit trail of all user actions with timestamp, user ID, role, and action description.                       | High         |
| FR-RB-007  | The system shall enforce password complexity rules and support multi-factor authentication for all administrative roles.                  | High         |
| FR-RB-008  | The system shall automatically lock accounts after 5 consecutive failed login attempts.                                                   | Medium       |
| FR-RB-009  | The system shall provide a bulk import feature that allows the Company Admin (and the Super Admin) to create Distributor (Depot Operator) user accounts by uploading an Excel file (.xlsx) directly into the system, instead of creating each user one at a time. The system shall publish a downloadable Excel template with the required columns (e.g., Username, Full Name, Citizen ID, Mobile Number, Email, Depot ID, Role). Upon upload the system shall validate every row, display a preview with row‑level success/error indicators, allow the admin to fix or skip invalid rows, and then create all valid user accounts in a single transaction. A summary report (rows processed, created, skipped, failed with reasons) shall be displayed and downloadable after the import. | High         |
| FR-RB-010  | All user accounts created through the system – whether created individually or via the Excel import defined in FR-RB-009 – shall be provisioned with the same configurable default initial password (no per‑user random password generation is required). On the first successful sign‑in, the system shall force the user to change this initial password before granting access to any other screen. The new password shall be required to satisfy the password complexity rules defined in FR-RB-007, and reuse of the default initial password shall be rejected. The default initial password value itself shall be configurable by Super Admin and stored hashed at rest. | High         |

## 3.7 Monitoring and Strategy Module

### 3.7.1 Description

This module provides strategic monitoring capabilities for government officials and planners to oversee fuel distribution, monitor reserves, identify trends, and make informed decisions during normal operations and crisis situations.

### 3.7.2 Functional Requirements

|            |                                                                                                                                                                                                                                                                                                                   |              |
| ---------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------ |
| **Req ID** | **Requirement**                                                                                                                                                                                                                                                                                                   | **Priority** |
| FR-MS-001  | The system shall provide a real-time dashboard showing national fuel distribution volumes by region, depot, and vehicle category.                                                                                                                                                                                 | High         |
| FR-MS-002  | The system shall display fuel reserve levels at each depot and aggregated by region.                                                                                                                                                                                                                              | High         |
| FR-MS-003  | The system shall generate alerts when fuel reserves at any depot fall below configurable threshold levels.                                                                                                                                                                                                        | High         |
| FR-MS-004  | The system shall provide historical trend analysis of fuel consumption patterns over configurable time periods.                                                                                                                                                                                                   | Medium       |
| FR-MS-005  | The system shall provide geographic heat maps showing fuel distribution density across the country.                                                                                                                                                                                                               | Medium       |
| FR-MS-006  | The system shall support drill-down analytics from national to regional to depot level.                                                                                                                                                                                                                           | Medium       |
| FR-MS-007  | The system shall generate daily, weekly, and monthly distribution reports exportable in PDF and Excel formats.                                                                                                                                                                                                    | High         |
| FR-MS-008  | The system shall provide misuse analytics showing flagged vehicles, location anomalies, and pattern-based detections across locations.                                                                                                                                                                            | High         |
| FR-MS-009  | The Management module shall provide a single Master Table CRUD where authorised users manually edit the common quota fields per vehicle type. The option to choose Partial or Complete disruption is removed; reduction of fuel availability is achieved by editing quota values directly (set to 0 to disallow). | High         |
| FR-MS-010  | The system shall provide forecasting indicators based on consumption trends and reserve levels to support strategic planning.                                                                                                                                                                                     | Low          |

## 3.8 Flagging and Misuse Detection Module

### 3.8.1 Functional Requirements

|            |                                                                                                                                |              |
| ---------- | ------------------------------------------------------------------------------------------------------------------------------ | ------------ |
| **Req ID** | **Requirement**                                                                                                                | **Priority** |
| FR-FL-001  | The system shall flag any vehicle that attempts to refuel when remaining quota is zero.                                        | High         |
| FR-FL-002  | The system shall flag any vehicle that refuels at two or more geographically distant depots within a configurable time window. | High         |
| FR-FL-003  | The system shall flag vehicles showing abnormal refueling frequency (configurable threshold).                                  | Medium       |
| FR-FL-004  | The system shall maintain a flag history for each vehicle accessible to administrators.                                        | Medium       |
| FR-FL-005  | The system shall support configurable flag severity levels: Warning, Suspicious, and Blocked.                                  | Medium       |
| FR-FL-006  | The system shall allow Super Admin to temporarily block a flagged vehicle from refueling pending investigation.                | High         |
| FR-FL-007  | The system shall generate automated reports of all flagged incidents for administrative review.                                | Medium       |

# 4\. Non-Functional Requirements

## 4.1 Performance Requirements

|            |                                   |                                       |
| ---------- | --------------------------------- | ------------------------------------- |
| **Req ID** | **Requirement**                   | **Target**                            |
| NFR-PE-001 | QR code generation response time  | \< 2 seconds                          |
| NFR-PE-002 | QR code scan and data retrieval   | \< 3 seconds                          |
| NFR-PE-003 | Concurrent users supported        | \> 200 simultaneous                   |
| NFR-PE-004 | Transaction processing throughput | \> 1,000 transactions/minute          |
| NFR-PE-005 | Dashboard data refresh interval   | \< 30 seconds                         |
| NFR-PE-006 | Report generation time            | \< 10 seconds for standard reports    |
| NFR-PE-007 | Database query response time      | \< 500 milliseconds (95th percentile) |

## 4.2 Availability and Reliability

  - System uptime: 99.9% availability

  - Automated failover with recovery time objective (RTO) of less than 5 minutes

  - Recovery point objective (RPO) of less than 1 minute (near-zero data loss)

  - Automated daily backups with 90-day retention

## 4.3 Scalability

  - Horizontal scaling capability to handle national-level traffic surges

  - Support for 0.1 million registered vehicles

  - Support for approximately 100 fuel depots (the total number of registered fuel depots in Bhutan)

  - Auto-scaling during peak hours and crisis periods

## 4.4 Security Requirements

|            |                                                                                    |              |
| ---------- | ---------------------------------------------------------------------------------- | ------------ |
| **Req ID** | **Requirement**                                                                    | **Priority** |
| NFR-SE-001 | All data transmission shall use TLS 1.3 encryption.                                | High         |
| NFR-SE-002 | Passwords shall be stored using bcrypt with a minimum cost factor of 12.           | High         |
| NFR-SE-003 | QR codes shall include a cryptographic signature to prevent forgery.               | High         |
| NFR-SE-004 | The system shall implement rate limiting on all public-facing endpoints.           | High         |
| NFR-SE-005 | All administrative actions shall be logged in an immutable audit trail.            | High         |
| NFR-SE-006 | The system shall undergo annual penetration testing and vulnerability assessments. | Medium       |
| NFR-SE-007 | Personal data (CID, phone) shall be encrypted at rest using AES-256.               | High         |
| NFR-SE-008 | Session tokens shall expire after 30 minutes of inactivity for distributor users.  | Medium       |
| NFR-SE-009 | OAuth authentication shall be mandatory for Super Admin and Company Admin roles.   | High         |

## 4.5 Usability

  - QR code generation shall be achievable in 3 clicks or fewer from the landing page

  - The distributor scanning interface shall be operable on small screens (mobile-friendly responsive web UI) and usable with one hand on a phone

  - All interfaces shall support English languages

  - Dashboard visualizations shall use colour-blind-friendly palettes

## 4.6 Compatibility

  - Responsive design supporting screen sizes from 320px to 2560px width

  - QR code scanner compatibility with standard device cameras (no special hardware required)

# 5\. System Architecture

## 5.1 High-Level Architecture

The NFDMS follows a microservices-based architecture deployed on cloud infrastructure. The system is composed of the following architectural layers:

**Presentation Layer**

A single responsive web application (mobile-friendly, no native mobile app) serves all user classes through modern browsers:

  - Public Web Portal (QR Generation and Quota Viewing)

  - Distributor Web Interface (QR Scanning and Refueling — responsive, runs on any browser with a camera)

  - Administration Dashboard (Management and Configuration)

  - Monitoring Dashboard (Analytics and Strategy)

**API Gateway Layer**

  - Centralized API gateway handling authentication, rate limiting, and request routing

  - Separate endpoints for public (unauthenticated) and private (authenticated) APIs

**Service Layer (Microservices)**

  - QR Code Service: Generation, validation, and lifecycle management

  - Quota Service: Allocation, tracking, deduction, and reset operations

  - Transaction Service: Refueling record processing and storage

  - User Management Service: Authentication, authorization, and RBAC

  - Reporting Service: Report generation and export

  - Flagging Service: Real-time misuse detection and alerting

  - Configuration Service: Master table and policy management

**Data Layer**

  - Primary relational database (PostgreSQL) for transactional data

  - Redis cache for session management and real-time quota lookups

  - Data warehouse for historical analytics and reporting

  - Object storage for QR code images and generated reports

## 5.2 System Architecture Diagram

The architecture follows a three-tier microservices structure. The presentation layer is a single responsive web application (mobile-friendly, no native mobile app) that provides four views for the four user classes: Public Portal, Distributor Web Interface, Admin Dashboard, and Monitoring Dashboard. All four views connect through an API Gateway. The API Gateway routes requests to seven microservices (QR Code, Quota, Transaction, User Management, Reporting, Flagging, Configuration). These services communicate with the data layer comprising PostgreSQL (primary), Redis (cache), a Data Warehouse, and Object Storage. The initial phase of the system is fully standalone with no integration to any external system (no national vehicle registry, no SMS gateway, no receipt printer).

![System Architecture](diagrams/02_system_architecture.png)

## 5.3 Data Flow Diagram

### 5.3.1 QR Code Generation Flow

1\. Vehicle owner enters vehicle details on the public portal (registration number, Vehicle Type, owner CID, mobile number, chassis number).

2\. System accepts the details as submitted (no external registry validation in the initial phase).

3\. QR Code Service generates a unique, cryptographically signed QR code and computes the Unique Vehicle ID.

4\. QR code is displayed on screen and available for download.

5\. Vehicle record is created/updated in the database with the new QR code reference.

![QR Code Generation Flow](diagrams/03_qr_generation_flow.png)

### 5.3.2 Refueling Transaction Flow

1\. Distributor logs into the system and selects the scanning interface.

2\. Distributor scans the vehicle QR code using the device camera.

3\. System decodes and validates the QR code (signature check, active status).

4\. Quota Service retrieves the remaining quota for the vehicle.

5\. System displays vehicle details and remaining quota to the distributor.

6\. Distributor enters the litres to be dispensed.

7\. System validates the amount against remaining quota.

8\. If valid: deducts from quota and records the transaction with depot location. No receipt is generated and no SMS notification is sent to the vehicle owner in the initial phase.

9\. If over-quota: flags the vehicle, alerts the distributor, blocks dispensing.

![Refueling Transaction Flow](diagrams/04_refueling_flow.png)

### 5.3.3 Crisis Mode Activation Flow

1\. Super Admin or authorized monitoring user identifies a fuel supply crisis.

2\. Admin switches the system distribution mode (Normal to Partial or Total Disruption).

3\. Configuration Service updates the active policy across all services.

4\. Quota Service recalculates all active quotas based on the new mode.

5\. Restricted vehicle categories are blocked from refueling.

6\. Monitoring dashboard reflects the new mode and updated distribution rules.

![Crisis Mode Activation Flow](diagrams/05_crisis_mode_flow.png)

### 5.3.4 Master Table Configuration CRUD Flow

The Super Admin manages the Vehicle Categories master table from the Management Module. Common fields (Vehicle Type, two-letter Identifier, Fuel Type, Quota Litres, Active flag) are edited directly. Setting a quota to 0 blocks all refuelling for that vehicle type. Every change is versioned and propagated by the Configuration Service.

![Master Table CRUD Flow](diagrams/06_master_table_flow.png)

### 5.3.5 User Management & RBAC Flow

Distributor accounts can be created either individually or in bulk via the Excel import feature (FR-RB-009). All accounts are provisioned with the same configurable default initial password and the user is forced to change it on first sign-in (FR-RB-010).

![User Management Flow](diagrams/07_user_management_flow.png)

### 5.3.6 Flagging & Misuse Detection Flow

The Flagging Service evaluates each transaction (and runs periodic batch scans) against rules such as over-quota attempts, geographic anomalies, frequency spikes, and zero-quota attempts. Triggered rules raise a FlagIncident and notify the Monitoring Dashboard.

![Flagging & Misuse Detection Flow](diagrams/08_flagging_flow.png)

# 6\. Data Model

## 6.1 Entity Relationship Overview

The following describes the core entities and their relationships in the NFDMS database. The complete ER diagram is shown below.

![NFDMS Entity Relationship Diagram](diagrams/01_er_diagram.png)

### 6.1.1 Core Entities

|                    |                                              |                                                                                                                                                                                                                                                                                                                   |
| ------------------ | -------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Entity**         | **Description**                              | **Key Attributes**                                                                                                                                                                                                                                                                                                |
| Vehicle            | Registered vehicle in the system             | unique\_vehicle\_id (PK, = TypeInitial + RegNoNoHyphens), registration\_no, category\_id (FK), vehicle\_type, owner\_cid, chassis\_no, fuel\_type, qr\_code\_ref, status. Note: registration\_no is no longer unique on its own – the same registration\_no may exist for multiple vehicle\_type values (Bhutan). |
| VehicleCategory    | Master table of vehicle classifications      | category\_id (PK), name, description, is\_active                                                                                                                                                                                                                                                                  |
| FuelQuotaConfig    | Quota settings per category per mode         | config\_id (PK), category\_id (FK), mode, weekly\_quota\_litres, crisis\_allowed\_flag                                                                                                                                                                                                                            |
| QuotaBalance       | Current quota balance per vehicle            | vehicle\_reg\_no (FK), period\_start, quota\_allocated, quota\_used, quota\_remaining                                                                                                                                                                                                                             |
| Transaction        | Individual refueling transaction record      | txn\_id (PK), vehicle\_reg\_no (FK), depot\_id (FK), distributor\_id (FK), litres\_dispensed, timestamp, location\_lat, location\_lng                                                                                                                                                                             |
| Depot              | Fuel distribution station                    | depot\_id (PK), company\_id (FK), name, address, district, gps\_lat, gps\_lng, fuel\_reserve\_litres                                                                                                                                                                                                              |
| DistributorCompany | Fuel distribution company                    | company\_id (PK), name, registration\_no, admin\_user\_id (FK)                                                                                                                                                                                                                                                    |
| User               | System user (distributors, admins, monitors) | user\_id (PK), username, password\_hash, role, company\_id (FK), depot\_id (FK), status, mfa\_enabled                                                                                                                                                                                                             |
| FlagIncident       | Flagged suspicious activity record           | flag\_id (PK), vehicle\_reg\_no (FK), flag\_type, severity, description, timestamp, resolved\_flag                                                                                                                                                                                                                |
| AuditLog           | Immutable log of all system actions          | log\_id (PK), user\_id, action, entity, entity\_id, timestamp, details\_json                                                                                                                                                                                                                                      |
| DistributionMode   | Current system distribution mode             | mode\_id (PK), mode\_name, is\_active, activated\_by, activated\_at                                                                                                                                                                                                                                               |

### 6.1.2 Key Relationships

  - Vehicle belongs to one VehicleCategory (many-to-one)

  - FuelQuotaConfig maps VehicleCategory to quota amounts per DistributionMode (many-to-many)

  - QuotaBalance tracks the current weekly quota for each Vehicle (one-to-one per period)

  - Transaction links a Vehicle to a Depot and Distributor User (many-to-one for each)

  - Depot belongs to one DistributorCompany (many-to-one)

  - User is assigned to one Depot (for Distributor role) or one Company (for Admin role)

  - FlagIncident references a Vehicle and optionally a Transaction

# 7\. Appendices

## Appendix A: Use Case Summary

|                 |                               |                       |                       |
| --------------- | ----------------------------- | --------------------- | --------------------- |
| **Use Case ID** | **Use Case Name**             | **Primary Actor**     | **Module**            |
| UC-001          | Generate Vehicle QR Code      | Vehicle Owner         | QR Code Generation    |
| UC-002          | View Fuel Quota Balance       | Vehicle Owner         | Client Interface      |
| UC-003          | View Refueling History        | Vehicle Owner         | Client Interface      |
| UC-004          | Raise Misuse Dispute          | Vehicle Owner         | Client Interface      |
| UC-005          | Scan QR and Process Refueling | Distributor           | Distributor Interface |
| UC-006          | View Depot Reports            | Distributor           | Distributor Interface |
| UC-007          | Create Company Admin          | Super Admin           | RBAC Module           |
| UC-008          | Configure Vehicle Quotas      | Super Admin           | Master Table Config   |
| UC-009          | Activate Crisis Mode          | Super Admin           | Crisis Management     |
| UC-010          | Create Depot Distributor      | Company Admin         | RBAC Module           |
| UC-011          | Monitor National Distribution | Monitoring User       | Monitoring Module     |
| UC-012          | Review Flagged Vehicles       | Super Admin / Monitor | Flagging Module       |
| UC-013          | Block Flagged Vehicle         | Super Admin           | Flagging Module       |
| UC-014          | Generate Strategic Reports    | Monitoring User       | Monitoring Module     |

## Appendix B: Glossary

|                   |                                                                                                          |
| ----------------- | -------------------------------------------------------------------------------------------------------- |
| **Term**          | **Definition**                                                                                           |
| Depot             | An authorized fuel filling station registered in the NFDMS                                               |
| Distribution Mode | The operational state of the fuel distribution system: Normal, Partial Distribution, or Total Disruption |
| Flag              | A system-generated alert indicating suspicious or non-compliant refueling activity                       |
| Override          | A feature allowing QR code regeneration when the registered mobile number changes                        |
| Quota Cycle       | The recurring period (weekly by default) during which fuel quotas are active before resetting            |
| Transaction Token | A unique cryptographic identifier embedded in each QR code to prevent duplication                        |

*End of Document*
