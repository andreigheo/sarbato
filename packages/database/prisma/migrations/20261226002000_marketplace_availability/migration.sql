-- Only a single public day status, never booking IDs, individual hours or private notes.
CREATE FUNCTION public.weddingos_marketplace_availability(orgs uuid[], day_key date)
RETURNS TABLE(id uuid,status text)
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = public, pg_temp
SET row_security = off
AS $$
 SELECT p.vendor_organization_id,
   CASE WHEN bool_or(b.status IN ('BOOKED','UNAVAILABLE')) THEN 'UNAVAILABLE'
        WHEN bool_or(b.status = 'TENTATIVE') THEN 'TENTATIVE'
        WHEN bool_or(b.status = 'AVAILABLE') THEN 'AVAILABLE'
        ELSE 'UNKNOWN' END
 FROM public.vendor_profiles p
 JOIN public.vendor_availability_blocks b ON b.vendor_organization_id=p.vendor_organization_id
 WHERE p.vendor_organization_id=ANY(orgs)
   AND p.publication_status='PUBLISHED'
   AND public.weddingos_public_vendor_organization_active(p.vendor_organization_id)
   AND NULLIF(current_setting('app.current_user_id',true),'') IS NOT NULL
   AND b.deleted_at IS NULL AND b.start_at < day_key+1 AND b.end_at > day_key
 GROUP BY p.vendor_organization_id;
$$;
REVOKE ALL ON FUNCTION public.weddingos_marketplace_availability(uuid[],date) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.weddingos_marketplace_availability(uuid[],date) TO weddingos_app;

CREATE FUNCTION public.weddingos_booking_conflict(target_booking uuid, starts timestamp, ends timestamp)
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = public, pg_temp
SET row_security = off
AS $$
 SELECT EXISTS(
   SELECT 1 FROM public.vendor_bookings v
   JOIN public.vendor_availability_blocks b ON b.vendor_organization_id=v.vendor_organization_id
   WHERE v.id=target_booking AND public.weddingos_has_workspace_access(v.workspace_id)
     AND b.booking_id IS DISTINCT FROM v.id AND b.status IN ('BOOKED','UNAVAILABLE')
     AND b.deleted_at IS NULL AND b.start_at < ends AND b.end_at > starts
 );
$$;
REVOKE ALL ON FUNCTION public.weddingos_booking_conflict(uuid,timestamp,timestamp) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.weddingos_booking_conflict(uuid,timestamp,timestamp) TO weddingos_app;
