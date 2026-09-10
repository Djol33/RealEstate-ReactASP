/* =====================================================================
   POTPUNO CISCENJE (Grupa A + B)
   A) test-smece koje su testovi napravili ('PW test' / 'pw.' / 'pw-test-')
   B) istorijski visak: soft-deleted (is_active=0) oglasi i deaktivirani
      korisnici + SVI zapisi koji vise za njih
      (hero_banner, report, view, wishlist, slike, amenity veze, ...)

   Napravljen bekap: backups\phpapp_precleanup_*.bak
   Sve u JEDNOJ transakciji. Na kraju je provera pa COMMIT.
   Ako nesto ne valja -> ROLLBACK (na dnu).
   NIKAD ne dira SystemUser (id 38).
   ===================================================================== */
USE phpapp;
GO
BEGIN TRANSACTION;

/* --- 1. Korisnici za brisanje: test + deaktivirani (osim SystemUser) --- */
DECLARE @delUsers TABLE (id INT PRIMARY KEY);
INSERT INTO @delUsers (id)
SELECT id FROM phpapp.[user]
WHERE id <> 38
  AND ( email LIKE 'pw.%' OR email LIKE 'pw-test-%' OR is_active = 0 );

/* --- 2. Oglasi za brisanje: test + soft-deleted + svi od gornjih usera --- */
DECLARE @delListings TABLE (id BIGINT PRIMARY KEY);
INSERT INTO @delListings (id)
SELECT id FROM phpapp.realestate
WHERE title LIKE 'PW test%'
   OR is_active = 0
   OR owner IN (SELECT id FROM @delUsers);

/* =====================================================================
   3. Brisanje zavisnosti (deca prvo)
   ===================================================================== */

/* -- zavisnosti OGLASA koji se brisu -- */
DELETE FROM phpapp.realestate_image    WHERE id_post        IN (SELECT id FROM @delListings);
DELETE FROM phpapp.realestate_amenity  WHERE realestate_id  IN (SELECT id FROM @delListings);
DELETE FROM phpapp.realestate_view     WHERE realestate_id  IN (SELECT id FROM @delListings);
DELETE FROM phpapp.realestate_report   WHERE realestate_id  IN (SELECT id FROM @delListings);
DELETE FROM phpapp.hero_banner_request WHERE realestate_id  IN (SELECT id FROM @delListings);
DELETE FROM phpapp.wishlist            WHERE realestate_id  IN (SELECT id FROM @delListings);

/* -- zavisnosti KORISNIKA koji se brisu -- */
DELETE FROM phpapp.wishlist             WHERE user_id      IN (SELECT id FROM @delUsers);
DELETE FROM phpapp.realestate_report    WHERE reported_by  IN (SELECT id FROM @delUsers);
DELETE FROM phpapp.hero_banner_request  WHERE requested_by IN (SELECT id FROM @delUsers);
DELETE FROM phpapp.password_reset_token WHERE user_id      IN (SELECT id FROM @delUsers);
DELETE FROM phpapp.message              WHERE sender_id    IN (SELECT id FROM @delUsers)
                                           OR receiver_id  IN (SELECT id FROM @delUsers);
DELETE FROM phpapp.support              WHERE id_user      IN (SELECT id FROM @delUsers)
                                           OR email LIKE 'pw.%';
DELETE FROM phpapp.company               WHERE fk_id       IN (SELECT id FROM @delUsers);
DELETE FROM phpapp.user_basic            WHERE fk_id       IN (SELECT id FROM @delUsers);

/* =====================================================================
   4. Dodatno: visak koji vise za oglase koji ce OSTATI aktivni ali
      su zapisi vezani za vec-obrisane oglase van gornjeg skupa
      (sigurnosno ciscenje pravih sirocica po id-u)
   ===================================================================== */
DELETE FROM phpapp.hero_banner_request WHERE realestate_id NOT IN (SELECT id FROM phpapp.realestate WHERE id NOT IN (SELECT id FROM @delListings));
DELETE FROM phpapp.realestate_report   WHERE realestate_id NOT IN (SELECT id FROM phpapp.realestate WHERE id NOT IN (SELECT id FROM @delListings));
DELETE FROM phpapp.realestate_view     WHERE realestate_id NOT IN (SELECT id FROM phpapp.realestate WHERE id NOT IN (SELECT id FROM @delListings));

/* --- 5. Sami OGLASI pa KORISNICI --- */
DELETE FROM phpapp.realestate WHERE id IN (SELECT id FROM @delListings);
DELETE FROM phpapp.[user]     WHERE id IN (SELECT id FROM @delUsers);

/* --- 6. Test amenities i contact reasons --- */
DELETE FROM phpapp.realestate_amenity
  WHERE amenity_id IN (SELECT id FROM phpapp.amenity WHERE name LIKE 'PW test%');
DELETE FROM phpapp.amenity WHERE name LIKE 'PW test%';

DELETE FROM phpapp.support
  WHERE reason_id IN (SELECT id FROM phpapp.contact_reason WHERE name LIKE 'PW test%');
DELETE FROM phpapp.contact_reason WHERE name LIKE 'PW test%';

/* =====================================================================
   7. Provera - sve treba da bude 0 osim "ostalo aktivnih"
   ===================================================================== */
SELECT 'PW oglasi'            AS sta, COUNT(*) AS kol FROM phpapp.realestate   WHERE title LIKE 'PW test%'
UNION ALL SELECT 'soft-deleted oglasi', COUNT(*) FROM phpapp.realestate        WHERE is_active = 0
UNION ALL SELECT 'pw korisnici',        COUNT(*) FROM phpapp.[user]            WHERE (email LIKE 'pw.%' OR email LIKE 'pw-test-%') AND id<>38
UNION ALL SELECT 'deaktivirani useri',  COUNT(*) FROM phpapp.[user]            WHERE is_active=0
UNION ALL SELECT 'PW amenity',          COUNT(*) FROM phpapp.amenity           WHERE name LIKE 'PW test%'
UNION ALL SELECT 'PW reason',           COUNT(*) FROM phpapp.contact_reason    WHERE name LIKE 'PW test%'
UNION ALL SELECT 'hero_banner sirocici',COUNT(*) FROM phpapp.hero_banner_request h WHERE NOT EXISTS (SELECT 1 FROM phpapp.realestate r WHERE r.id=h.realestate_id)
UNION ALL SELECT 'report sirocici',     COUNT(*) FROM phpapp.realestate_report rr WHERE NOT EXISTS (SELECT 1 FROM phpapp.realestate r WHERE r.id=rr.realestate_id)
UNION ALL SELECT '>> OSTALO aktivnih oglasa', COUNT(*) FROM phpapp.realestate  WHERE is_active=1
UNION ALL SELECT '>> OSTALO aktivnih usera',  COUNT(*) FROM phpapp.[user]      WHERE is_active=1;

COMMIT TRANSACTION;
/* Ako brojevi ne valjaju, umesto COMMIT pokreni:  ROLLBACK TRANSACTION; */
